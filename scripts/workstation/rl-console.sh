#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# rl-console.sh
#
# Opens the operator's console: the tmux session rl-console, whose window "work" keeps the
# conversation with Claude Code apart from the background work (quiet-interface decisions 1,
# 2 and 4, answered 2026-12-31). Two panes on top, three on the bottom:
#
#   1 claude        Claude Code in the repo, started in the fullscreen renderer
#                   (CLAUDE_CODE_NO_FLICKER=1) and focus view (--settings '{"viewMode":"focus"}'),
#                   both for this launch only, so the user settings are left alone
#   2 conversation  tools/claude_console.py conversation --follow, for the session pane 1 starts
#   3 decisions     the Decisions section, the runs waiting for approval and the pace line
#   4 agents        the background work the hooks reported (background-tasks.json): needs you
#                   and error first, in reverse video and bold, then running; after each drawing
#                   it sends a desktop notification for a new event when pane 1 is not on
#                   screen (agents --notify)
#   5 open items    the whole of open-items.md, scrollable, reloading when it changes
#
# A second window, "shell", holds a spare shell. tmux's prefix + z zooms a pane to the full
# window and back. Mouse mode, the pane titles on the top borders and remain-on-exit failed (a
# pane whose command fails stays open with its error) are set on this session only, and
# remain-on-exit on for pane 5, so quitting it with q leaves the pane for respawn-pane;
# ~/.tmux.conf is left alone. Claude Code must be on PATH before the session is built, since
# pane 1 is the session's first pane and a pane that exits at once would end the session before
# remain-on-exit is set. A second run attaches to the session and changes nothing.
#
# --test starts pane 1 for a trial session that must not take over the coordinator's work:
# Claude Code gets --disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor (it
# cannot start a subagent, a monitor or a scheduled task) and CLAUDE_CODE_DISABLE_CRON=1 (the
# scheduler is off). Every project hook still runs, since the guard hook is a security control.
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
  readonly SESSION="rl-console"
  readonly WINDOW="work"
  readonly CONSOLE_TOOL="tools/claude_console.py"
  # The size the session is built at when no terminal gives one; tmux resizes the window to
  # the client when it attaches
  readonly DEFAULT_COLS=200
  readonly DEFAULT_LINES=50

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_USAGE=64   # Invalid option or missing argument
  readonly ERR_NO_TMUX=69 # tmux or Claude Code (claude) is not installed
  readonly ERR_CONFIG=78  # The repo is not a russetleaf-docs clone with the console tool

  # Global variables
  no_color="false"
  verbose="false"
  attach="true"
  dry_run="false"
  repo="${HOME}/GitHub/russetleaf-docs"
  test_mode="false"
  pane_id=""
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose, attach, dry_run, repo, test_mode (set)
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
      --no-attach)
        attach="false"
        ;;
      --dry-run)
        dry_run="true"
        ;;
      --test)
        test_mode="true"
        ;;
      -C | --repo)
        if [[ $# -eq 0 || -z "$1" ]]; then
          die "${ERR_USAGE}" "${param} needs a path (see ${SCRIPT_NAME} --help)"
        fi
        repo="$1"
        shift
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
Usage: ${SCRIPT_NAME} [-h|--help] [--no-attach] [--dry-run] [--test]
                     [-C|--repo PATH] [-n|--no-color] [-v|--verbose]

Opens the tmux session ${SESSION}: Claude Code in focus view on the left of the top row, the
conversation beside it, and the decisions, the background agents and the open items on the
bottom row. When the session exists, attaches to it and changes nothing.

Available options:
  -h|--help       Display help
  --no-attach     Build the session and leave it detached
  --dry-run       Print the tmux commands without running them
  --test          Start Claude Code for a trial run: the Agent, CronCreate,
                  ScheduleWakeup, RemoteTrigger and Monitor tools are removed
                  (--disallowedTools) and the scheduler is off
                  (CLAUDE_CODE_DISABLE_CRON=1); every project hook still runs
  -C|--repo PATH  The russetleaf-docs clone to work in (default: ~/GitHub/russetleaf-docs)
  -n|--no-color   Turn off text colors (also off when NO_COLOR is set, or the
                  output is not a terminal)
  -v|--verbose    Trace every command

Exit codes:
  0    Success
  64   Invalid option or missing argument
  69   tmux or Claude Code (claude) is not installed or not on PATH
       (scripts/workstation/setup-ubuntu.sh installs both)
  78   The repo is not a russetleaf-docs clone with ${CONSOLE_TOOL}
  Any other non-zero code is that of the command that failed.
EOF
}

########################################
# Check that tmux and Claude Code are installed and the repo holds the console tool (not in a
# dry run)
# Globals:
#   dry_run, repo, CONSOLE_TOOL, ERR_NO_TMUX, ERR_CONFIG (read)
# Arguments:
#   None
########################################
function check_requirements() {
  if [[ "${dry_run}" == "true" ]]; then
    return 0
  fi
  if ! command -v tmux >/dev/null 2>&1; then
    die "${ERR_NO_TMUX}" "tmux is not installed; run scripts/workstation/setup-ubuntu.sh"
  fi
  if ! command -v claude >/dev/null 2>&1; then
    die "${ERR_NO_TMUX}" "Claude Code (claude) is not on PATH; run scripts/workstation/setup-ubuntu.sh, or open a new terminal if it was just installed"
  fi
  if [[ ! -f "${repo}/${CONSOLE_TOOL}" ]]; then
    die "${ERR_CONFIG}" "${repo} has no ${CONSOLE_TOOL}; give the russetleaf-docs clone with --repo"
  fi
}

########################################
# Run a tmux command, or print it in a dry run
# Globals:
#   dry_run (read)
# Arguments:
#   $@ (required): tmux's arguments
# Outputs:
#   In a dry run, writes the command to stdout
########################################
function tmux_cmd() {
  if [[ "${dry_run}" == "true" ]]; then
    printf 'tmux'
    printf ' %q' "$@"
    printf '\n'
    return 0
  fi
  tmux "$@"
}

########################################
# Run a tmux command that creates a pane and printing its ID (-P -F '#{pane_id}'), keeping the
# ID; in a dry run, print the command and keep a placeholder
# Globals:
#   dry_run (read)
#   pane_id (set)
# Arguments:
#   $1 (required): Placeholder for the ID in a dry run, such as %claude
#   $@ (required): tmux's arguments, after the placeholder
# Outputs:
#   In a dry run, writes the command to stdout
########################################
function tmux_pane() {
  local placeholder="$1"
  shift

  if [[ "${dry_run}" == "true" ]]; then
    tmux_cmd "$@"
    pane_id="${placeholder}"
    return 0
  fi
  pane_id="$(tmux "$@")"
}

########################################
# Attach to the session: switch the client when already inside tmux
# Globals:
#   SESSION, TMUX (read)
# Arguments:
#   None
########################################
function attach_session() {
  if [[ -n "${TMUX:-}" ]]; then
    tmux_cmd switch-client -t "=${SESSION}"
  else
    tmux_cmd attach-session -t "=${SESSION}"
  fi
}

########################################
# A new UUID for the Claude Code session in pane 1, so pane 2 follows that session
# Arguments:
#   None
# Outputs:
#   Writes the UUID to stdout
########################################
function new_session_id() {
  if [[ -r /proc/sys/kernel/random/uuid ]]; then
    cat /proc/sys/kernel/random/uuid
  else
    python3 -c 'import uuid; print(uuid.uuid4())'
  fi
}

########################################
# The terminal's size, or the default when there is no terminal. It runs in a process
# substitution, whose standard output is a pipe, so the terminal is looked for on standard input
# and standard error, which stty reads
# Globals:
#   DEFAULT_COLS, DEFAULT_LINES (read)
# Arguments:
#   None
# Outputs:
#   Writes "<columns> <lines>" to stdout
########################################
function terminal_size() {
  local size=""

  if command -v stty >/dev/null 2>&1; then
    if [[ -t 0 ]]; then
      size="$(stty size 2>/dev/null || true)"
    elif [[ -t 2 ]]; then
      size="$(stty size <&2 2>/dev/null || true)"
    fi
  fi
  if [[ "${size}" =~ ^([0-9]+)\ ([0-9]+)$ && "${BASH_REMATCH[1]}" -gt 0 ]]; then
    printf '%s %s\n' "${BASH_REMATCH[2]}" "${BASH_REMATCH[1]}"
  else
    printf '%s %s\n' "${DEFAULT_COLS}" "${DEFAULT_LINES}"
  fi
}

########################################
# Give a pane its title, on the pane and in the user option the border shows (a program can
# change a pane's title, as Claude Code does, but not the user option)
# Arguments:
#   $1 (required): Pane ID
#   $2 (required): Title
########################################
function title_pane() {
  tmux_cmd select-pane -t "$1" -T "$2"
  tmux_cmd set-option -p -t "$1" @rl_title "$2"
}

########################################
# Build the session: five panes in the work window, then the shell window
# Globals:
#   SESSION, WINDOW, CONSOLE_TOOL, repo, test_mode (read)
#   pane_id (set by tmux_pane)
# Arguments:
#   None
########################################
function build_session() {
  local session_id cols lines target claude bottom conversation agents items
  local -a claude_cmd

  log_step "Building the tmux session ${SESSION}"
  session_id="$(new_session_id)"
  read -r cols lines < <(terminal_size)
  target="=${SESSION}:${WINDOW}"

  claude_cmd=(env CLAUDE_CODE_NO_FLICKER=1)
  if [[ "${test_mode}" == "true" ]]; then
    claude_cmd+=(CLAUDE_CODE_DISABLE_CRON=1)
  fi
  claude_cmd+=(claude --session-id "${session_id}" --settings '{"viewMode":"focus"}')
  if [[ "${test_mode}" == "true" ]]; then
    # Kept last; nothing follows it
    claude_cmd+=(--disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor)
  fi

  # 1 claude (the whole window, until it is split)
  tmux_pane "%claude" new-session -d -P -F '#{pane_id}' -s "${SESSION}" -n "${WINDOW}" \
    -c "${repo}" -x "${cols}" -y "${lines}" "${claude_cmd[@]}"
  claude="${pane_id}"
  # Set before the other panes start, so a pane whose command fails at once stays open
  tmux_cmd set-option -w -t "${target}" remain-on-exit failed
  tmux_cmd set-option -w -t "${target}" pane-border-status top
  tmux_cmd set-option -w -t "${target}" pane-border-format ' #{@rl_title} '
  tmux_cmd set-option -t "=${SESSION}:" mouse on

  # The bottom row (3 decisions), 40% of the height
  tmux_pane "%decisions" split-window -v -d -P -F '#{pane_id}' -l 40% -t "${claude}" -c "${repo}" \
    watch -t -n 10 python3 "${CONSOLE_TOOL}" decisions
  bottom="${pane_id}"
  # 2 conversation, the right 45% of the top row
  tmux_pane "%conversation" split-window -h -d -P -F '#{pane_id}' -l 45% -t "${claude}" -c "${repo}" \
    python3 "${CONSOLE_TOOL}" conversation --follow --repo "${repo}" --session "${session_id}"
  conversation="${pane_id}"
  # 4 agents and 5 open items: the bottom row in thirds
  tmux_pane "%agents" split-window -h -d -P -F '#{pane_id}' -l 67% -t "${bottom}" -c "${repo}" \
    watch -c -t -n 5 python3 "${CONSOLE_TOOL}" agents --ansi --notify
  agents="${pane_id}"
  tmux_pane "%items" split-window -h -d -P -F '#{pane_id}' -l 50% -t "${agents}" -c "${repo}" \
    python3 "${CONSOLE_TOOL}" openitems
  items="${pane_id}"
  # Pane 5 quits with q (exit code 0); the pane stays, for respawn-pane to start it again
  tmux_cmd set-option -p -t "${items}" remain-on-exit on

  title_pane "${claude}" "1 claude"
  title_pane "${conversation}" "2 conversation"
  title_pane "${bottom}" "3 decisions, approvals and pace"
  title_pane "${agents}" "4 agents"
  title_pane "${items}" "5 open items"

  tmux_cmd new-window -d -t "=${SESSION}:" -n shell -c "${repo}"
  tmux_cmd select-window -t "${target}"
  tmux_cmd select-pane -t "${claude}"
  log_ok "Session ${SESSION} built (Claude Code session ${session_id})."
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

  check_requirements
  if [[ "${dry_run}" != "true" ]] && tmux has-session -t "=${SESSION}" 2>/dev/null; then
    log_ok "Session ${SESSION} exists; attaching."
  else
    build_session
  fi
  if [[ "${attach}" == "true" ]]; then
    attach_session
  fi
}

########################################
# Invoke main function
########################################
main "$@"
