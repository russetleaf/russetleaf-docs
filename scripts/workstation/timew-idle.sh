#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# timew-idle.sh
#
# Stops Timewarrior when the workstation has been idle (no keyboard or mouse input)
# and Claude Code has not been working for 15 minutes, back-dating the stop to the
# later of the two, so time away is not counted as project work, but time Claude
# works while the operator is away is. The Claude Code hook
# tools/claude_activity_hook.py records each session as busy or done; a busy session
# heard from in the last 30 minutes keeps the timer running. It saves the tags it was tracking, and the Claude
# Code hook (tools/claude_timew_hook.py) starts them again with the operator's next
# message. A systemd user timer, installed by setup-ubuntu.sh, runs it every minute.
# It does nothing when Timewarrior is not tracking, or when no desktop session
# answers (the idle time comes from GNOME's idle monitor over D-Bus). A hold
# (--hold 3h) keeps the timer running through work away from the keyboard, such as
# building a server, until it expires or the operator's next message ends it.
#
# See docs/standards/bash.md for the standard this follows.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

########################################
# Initialize constants, exit codes and global variables
# Arguments:
#   None
########################################
function init_script() {
  # Constants
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  readonly SCRIPT_DIR
  readonly SCRIPT_NAME="${0##*/}"
  # Where the stopped tags are kept until the hook starts them again
  readonly STATE_FILE="${XDG_STATE_HOME:-${HOME}/.local/state}/russetleaf/timew-idle-stopped"
  # While this file holds a future time, the timer is not stopped for idleness
  readonly HOLD_FILE="${XDG_STATE_HOME:-${HOME}/.local/state}/russetleaf/timew-idle-hold"
  readonly ACTIVITY_DIR="${XDG_STATE_HOME:-${HOME}/.local/state}/russetleaf/claude-activity"
  readonly STALE_BUSY_MINUTES=30
  # The longest hold, so a forgotten one cannot keep the timer running for days
  readonly MAX_HOLD_MINUTES=720

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_USAGE=64 # Invalid option or missing argument

  # Global variables
  no_color="false"
  verbose="false"
  idle_minutes=15
  hold_minutes=""
  release="false"
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose, idle_minutes (set)
# Arguments:
#   $@ (optional): Options passed to the script
########################################
function parse_params() {
  local param

  while [[ $# -gt 0 ]]; do
    param="$1"
    shift
    case "${param}" in
      -h | --help)
        usage
        exit 0
        ;;
      --idle-minutes)
        if [[ $# -eq 0 || ! "$1" =~ ^[1-9][0-9]*$ ]]; then
          die "${ERR_USAGE}" "--idle-minutes needs a whole number of minutes (see ${SCRIPT_NAME} --help)"
        fi
        idle_minutes="$1"
        shift
        ;;
      --hold)
        if [[ $# -eq 0 || ! "$1" =~ ^([1-9][0-9]*)(m|h)$ ]]; then
          die "${ERR_USAGE}" "--hold needs a duration such as 90m or 3h (see ${SCRIPT_NAME} --help)"
        fi
        hold_minutes="${BASH_REMATCH[1]}"
        [[ "${BASH_REMATCH[2]}" == h ]] && hold_minutes="$((hold_minutes * 60))"
        if ((hold_minutes > MAX_HOLD_MINUTES)); then
          die "${ERR_USAGE}" "--hold is at most $((MAX_HOLD_MINUTES / 60))h"
        fi
        shift
        ;;
      --release)
        release="true"
        ;;
      -n | --no-color)
        no_color="true"
        ;;
      -v | --verbose)
        verbose="true"
        ;;
      *)
        die "${ERR_USAGE}" "invalid option: ${param} (see ${SCRIPT_NAME} --help)"
        ;;
    esac
  done
}

########################################
# Usage
# Arguments:
#   None
# Outputs:
#   Writes usage instructions to stdout
########################################
function usage() {
  cat <<EOF
Usage: ${SCRIPT_NAME} [-h|--help] [--idle-minutes N] [--hold DURATION | --release]
                    [-n|--no-color] [-v|--verbose]

Stops Timewarrior when the workstation has had no keyboard or mouse input, and
Claude Code has not been working, for N minutes, back-dating the stop to the later
of the two, and saves the tags it was tracking for the Claude Code hook to start
again. A Claude Code session heard from as busy in the last 30 minutes keeps the
timer running. Run every minute by the systemd
user timer rl-timew-idle.timer. With --hold, it instead keeps the timer running
through work away from the keyboard until the hold expires or the operator's next
message to Claude ends it; --release ends a hold.

Available options:
  -h|--help         Display help
  --idle-minutes N  Minutes without input before the timer stops (default: 15)
  --hold DURATION   Do not stop for idleness for this long (90m, 3h; at most 12h)
  --release         End a hold
  -n|--no-color     Turn off text colors (also off when NO_COLOR is set, or the
                    output is not a terminal)
  -v|--verbose      Trace every command

Exit codes:
  0    Success, including when nothing was tracked or no desktop session answered
  64   Invalid option or missing argument
  Any other non-zero code is that of the command that failed.
EOF
}

########################################
# Read a Timewarrior value without reading the terminal
# Arguments:
#   $1 (required): The DOM reference, e.g. dom.active
# Outputs:
#   Writes the value to stdout
# Returns:
#   Non-zero when timew fails
########################################
function timew_get() {
  timew get "$1" </dev/null 2>/dev/null
}

########################################
# Read how long the desktop has had no keyboard or mouse input
# Arguments:
#   None
# Outputs:
#   Writes the idle time in whole seconds to stdout
# Returns:
#   Non-zero when no desktop session answers
########################################
function idle_seconds() {
  local reply

  reply="$(gdbus call --session --dest org.gnome.Mutter.IdleMonitor \
    --object-path /org/gnome/Mutter/IdleMonitor/Core \
    --method org.gnome.Mutter.IdleMonitor.GetIdletime 2>/dev/null)" || return 1
  # The reply looks like "(uint64 20287,)", in milliseconds
  [[ "${reply}" =~ uint64\ ([0-9]+) ]] || return 1
  printf '%s\n' "$((BASH_REMATCH[1] / 1000))"
}

########################################
# Read how long Claude Code has not been working, from the activity hook's files
# Globals:
#   ACTIVITY_DIR, STALE_BUSY_MINUTES (read)
# Arguments:
#   None
# Outputs:
#   Writes 0 when a session is busy and was heard from in the last 30 minutes,
#   otherwise the seconds since the latest activity of any session; nothing when
#   no session has recorded any
########################################
function claude_idle_seconds() {
  local file state epoch now since least=""

  now="$(date +%s)"
  for file in "${ACTIVITY_DIR}"/*; do
    [[ -f "${file}" && "${file}" != *.tmp ]] || continue
    read -r state epoch <"${file}" || continue
    [[ "${epoch}" =~ ^[0-9]+$ ]] || continue
    since="$((now - epoch))"
    ((since < 0)) && since=0
    if [[ "${state}" == busy ]] && ((since < STALE_BUSY_MINUTES * 60)); then
      printf '0\n'
      return 0
    fi
    if [[ -z "${least}" ]] || ((since < least)); then
      least="${since}"
    fi
  done
  [[ -z "${least}" ]] || printf '%s\n' "${least}"
}

########################################
# Stop the tracked interval at the moment the input and Claude's work stopped,
# and save its tags
# Globals:
#   idle_minutes, STATE_FILE (read)
# Arguments:
#   None
# Outputs:
#   Writes what it stopped to stdout
########################################
function stop_if_idle() {
  local idle claude_idle start_epoch end_epoch end count i
  local -a tags=()

  [[ "$(timew_get dom.active || true)" == 1 ]] || return 0
  if [[ -f "${HOLD_FILE}" ]]; then
    if (($(<"${HOLD_FILE}") > $(date +%s))); then
      return 0
    fi
    rm -f "${HOLD_FILE}"
  fi
  idle="$(idle_seconds)" || return 0
  claude_idle="$(claude_idle_seconds)"
  if [[ -n "${claude_idle}" ]] && ((claude_idle < idle)); then
    idle="${claude_idle}"
  fi
  ((idle >= idle_minutes * 60)) || return 0

  count="$(timew_get dom.active.tag.count)"
  for ((i = 1; i <= count; i++)); do
    tags+=("$(timew_get "dom.active.tag.${i}")")
  done
  start_epoch="$(date -d "$(timew_get dom.active.start)" +%s)"
  end_epoch="$(($(date +%s) - idle))"
  end="$(date -d "@${end_epoch}" +%Y-%m-%dT%H:%M:%S)"

  mkdir -p "$(dirname "${STATE_FILE}")"
  printf '%s\n' "${end}" "${tags[@]}" >"${STATE_FILE}"
  if ((end_epoch > start_epoch)); then
    timew stop "${end}" :quiet </dev/null
    log_ok "Stopped '${tags[*]}' at ${end}, when the input and Claude's work stopped"
  else
    # The input and Claude's work stopped before this interval began, so none of it was work
    timew cancel :quiet </dev/null
    log_ok "Cancelled '${tags[*]}': no input or Claude work since it started"
  fi
}

########################################
# Start or end a hold
# Globals:
#   hold_minutes, release, HOLD_FILE (read)
# Arguments:
#   None
# Outputs:
#   Writes the hold's end to stdout
########################################
function set_hold() {
  local until

  if [[ "${release}" == "true" ]]; then
    rm -f "${HOLD_FILE}"
    log_ok "Hold ended: the timer stops again after ${idle_minutes} minutes without input"
    return 0
  fi
  until="$(($(date +%s) + hold_minutes * 60))"
  mkdir -p "$(dirname "${HOLD_FILE}")"
  printf '%s\n' "${until}" >"${HOLD_FILE}"
  log_ok "Hold until $(date -d "@${until}" +%H:%M), or the next message to Claude"
}

########################################
# Main function
# Arguments:
#   $@ (optional): Options passed to the script
########################################
function main() {
  init_script
  # shellcheck source=../lib/common.sh
  source "${SCRIPT_DIR}/../lib/common.sh"
  install_traps
  parse_params "$@"
  init_colors "${no_color}"
  if [[ "${verbose}" == "true" ]]; then
    enable_trace
  fi

  if [[ -n "${hold_minutes}" || "${release}" == "true" ]]; then
    set_hold
  else
    stop_if_idle
  fi
}

########################################
# Invoke main function
########################################
main "$@"
