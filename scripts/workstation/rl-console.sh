#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# rl-console.sh
#
# This program is licensed under the terms of the GNU General Public License v3.0.
#
# Opens the operator's console: the tmux session rl-console, whose window "work" keeps the
# conversation with Claude Code apart from the background work (quiet-interface decisions 1,
# 2 and 4, answered 2026-12-31). Two panes on top, three on the bottom:
#
#   1 claude        Claude Code in the repo, started in the fullscreen renderer
#                   (CLAUDE_CODE_NO_FLICKER=1) and focus view (--settings '{"viewMode":"focus"}'),
#                   both for this launch only, so the user settings are left alone, and with
#                   RL_CONSOLE=1, which marks it for the hooks as the console's session
#   2 conversation  tools/claude_console.py conversation --follow, for the session pane 1 starts
#   3 decisions     the Decisions section, the runs waiting for approval and the pace line
#   4 agents        background-tasks.json: needs you and error first, then running; it also
#                   sends the desktop notifications when pane 1 is not on screen (--notify)
#   5 open items    the whole of open-items.md, scrollable, reloading when it changes
#
# A second window, "shell", holds a spare shell. The console runs on its own tmux server (socket
# rl-console: every tmux call here is tmux -L rl-console), so its options never reach the
# operator's other tmux sessions, and `tmux ls` does not list it (`tmux -L rl-console ls` does).
# On that server it sets vi keys only (the operator's rule, 2027-01-01): mode-keys and
# status-keys vi, and in copy-mode-vi v to begin a selection, y to copy it to the Wayland
# clipboard with wl-copy, C-v for a rectangle, and a mouse drag copying with wl-copy too (GNOME
# Terminal ignores OSC 52, so set-clipboard cannot reach the clipboard). copy-command is set to
# wl-copy as well, so Enter, and any other copy-pipe with no command of its own, also copies to
# the clipboard. Panes 2 to 4 take no
# typing (select-pane -d); pane 1, Claude Code, and pane 5, the scrolling viewer, do. Mouse
# mode, the pane titles and remain-on-exit failed are set on this session only (remain-on-exit
# on for pane 5, so q leaves it for respawn-pane); ~/.tmux.conf is left alone. Claude Code must
# be on PATH first, since a first pane that exits at once would end the session. A second run
# attaches and changes nothing.
#
# setup-ubuntu.sh installs this script as ~/.local/bin/rl-console, a copy outside every clone,
# and scripts/lib/common.sh as ~/.local/lib/rl-console/common.sh, the only library the installed
# copy loads; when that file is missing, the copy stops with exit code 78 and asks for
# setup-ubuntu.sh to be run again. The copy counts as installed only when it is installed in
# ~/.local/bin (its folder, with links resolved, is ~/.local/bin); any other copy is a clone's
# (scripts/workstation/rl-console.sh) and loads ../lib/common.sh beside its folder, stopping with
# exit code 78 when that is missing (quiet-interface decision 7, answered D on 2027-01-01).
# --help works without the library. Before it builds a
# new session, it checks that the clone is on main, with no staged, unstaged or untracked changes
# (git status --porcelain) and not behind its last-fetched origin/main, since panes 2 to 5 and
# Claude Code's hooks run the clone's checkout, and an untracked module there would be imported
# too; otherwise it names what it found and asks whether to open the console anyway (default no;
# without a terminal it refuses). --any-branch skips the check.
#
# With no rl-console session, when the last build's Claude Code session ID of the same kind
# (a normal build's in console-resume, a --test build's in console-resume-test, both in the
# state folder) still has its transcript, the launcher offers to resume it (I1-239; default yes,
# also without a terminal): `claude --resume <id>` in pane 1, with --settings and
# --disallowedTools passed again, and pane 2 following the same ID. --new and --resume skip the
# question. The two kinds are kept apart, so a --test build never resumes the coordinator's
# conversation with RL_CONSOLE_TEST=1, and a normal build never resumes a trial conversation.
#
# --test starts pane 1 for a trial session that must not take over the coordinator's work:
# --disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor and
# CLAUDE_CODE_DISABLE_CRON=1 (the scheduler off), and RL_CONSOLE_TEST=1, which marks the session
# for the hooks as the console's test session. Every project hook still runs. Each build writes
# console-session, the session ID and "test=1" or "test=0", for the hooks.
#
# Both builds set RL_CONSOLE=1 in pane 1's environment, and only there. The hooks
# (tools/claude_open_items_hook.py, tools/claude_usage.py) read console-session on two paths,
# and each needs a variable set here as well as the session ID on its first line, since an
# agent can write the file but cannot set a variable for a Claude Code session already running:
# (a) the test session's exemption needs RL_CONSOLE_TEST=1 and "test=1" (quiet-interface
# decision 6, answered B on 2027-01-02); (b) the console session, whose replies leave out the
# Open items, background and Pace lines that pane 3 shows, needs RL_CONSOLE=1 and either flag
# (quiet-interface decision 9, answered C on 2027-01-02; risk R48). A session resumed outside
# this launcher has neither variable, so it keeps every line and check.
#
# Both builds, new or resumed, give pane 1's Claude Code the other four clones with --add-dir
# (~/GitHub/russetleaf-gitops, -infra, -wordpress and -llm-summarizer), so the coordinator can
# cd into one and merge a non-production pull request there with rl-agent-gh, which acts only
# in the clone it runs in and refuses -R (the decision of 2027-01-02, "Coordinator reach to the
# other four clones: A"). It adds folder reach only: files there follow the same permission
# rules as the docs clone, and the wrapper, its one-repository tokens and the merge gate are
# unchanged. Claude Code stops at startup on an --add-dir path that is not a directory, so a
# clone that is missing is skipped with a warning.

########################################
# Initialize constants, exit codes and global variables
# Arguments:
#   None
########################################
function init_script() {
  # Constants
  # Run through a link left from an earlier install, the script's own folder is the clone's
  # (readlink -f follows the link), so it counts as run from the clone (see load_library)
  local source="${BASH_SOURCE[0]}"
  if [[ -L "${source}" ]] && command -v readlink >/dev/null 2>&1; then
    source="$(readlink -f "${source}")"
  fi
  SCRIPT_DIR="$(cd -P "$(dirname "${source}")" && pwd -P)"
  readonly SCRIPT_DIR
  readonly SCRIPT_NAME="${0##*/}"
  readonly SESSION="rl-console"
  # The console's own tmux server (tmux -L), kept apart from the operator's other sessions; the
  # name is proposed and pending the operator (docs/standards/naming.md)
  readonly SOCKET="rl-console"
  readonly WINDOW="work"
  # What y, a mouse drag and Enter in copy mode pipe the selection to: the Wayland clipboard
  readonly COPY_COMMAND="wl-copy"
  # The most lines of git status --porcelain the clone check names
  readonly MAX_CHANGES=10
  readonly CONSOLE_TOOL="tools/claude_console.py"
  # The size the session is built at when no terminal gives one; tmux resizes the window to
  # the client when it attaches
  readonly DEFAULT_COLS=200
  readonly DEFAULT_LINES=50
  # The last build's Claude Code session ID and whether it used --test, for the hooks; and the
  # last session ID of each kind of build, for the offer to resume (I1-239)
  readonly STATE_DIR="${XDG_STATE_HOME:-${HOME}/.local/state}/russetleaf"
  readonly SESSION_FILE="${STATE_DIR}/console-session"
  readonly RESUME_FILE="${STATE_DIR}/console-resume"
  readonly RESUME_TEST_FILE="${STATE_DIR}/console-resume-test"
  # Claude Code's transcripts: <projects>/<repo path, each character other than a letter or digit
  # written as "-">/<session id>.jsonl
  readonly PROJECTS_DIR="${CLAUDE_CONFIG_DIR:-${HOME}/.claude}/projects"
  readonly UUID_RE='^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
  # The other four clones, given to pane 1's Claude Code with --add-dir when they exist, so the
  # coordinator can merge non-production pull requests there with rl-agent-gh, which acts only
  # in the clone it runs in (the decision of 2027-01-02, "Coordinator reach to the other four
  # clones: A")
  readonly CLONE_DIR="${HOME}/GitHub"
  readonly -a OTHER_CLONES=(russetleaf-gitops russetleaf-infra russetleaf-wordpress
    russetleaf-llm-summarizer)

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_USAGE=64      # Invalid option or missing argument
  readonly ERR_CLONE=65      # The clone is not on main, clean and up to date, and was not confirmed
  readonly ERR_NO_SESSION=66 # --resume found no saved session, or its transcript is gone
  readonly ERR_NO_TMUX=69    # tmux or Claude Code (claude) is not installed
  readonly ERR_CONFIG=78     # The repo has no console tool, or the launcher has no library

  # Global variables
  no_color="false"
  verbose="false"
  attach="true"
  dry_run="false"
  repo="${HOME}/GitHub/russetleaf-docs"
  test_mode="false"
  resume_choice="ask"
  resume_id=""
  pane_id=""
  any_branch="false"
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose, attach, dry_run, repo, test_mode, resume_choice (set)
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
      --any-branch)
        any_branch="true"
        ;;
      --new | --resume)
        if [[ "${resume_choice}" != "ask" && "${resume_choice}" != "${param#--}" ]]; then
          die "${ERR_USAGE}" "--new and --resume cannot be used together (see ${SCRIPT_NAME} --help)"
        fi
        resume_choice="${param#--}"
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
Usage: ${SCRIPT_NAME} [-h|--help] [--no-attach] [--dry-run] [--test] [--new|--resume]
                     [--any-branch] [-C|--repo PATH] [-n|--no-color] [-v|--verbose]

Opens the tmux session ${SESSION}: Claude Code in focus view on the left of the top row, the
conversation beside it, and the decisions, the background agents and the open items on the
bottom row. When the session exists, attaches to it and changes nothing. When it does not,
and the last build's Claude Code session can still be resumed, asks whether to resume it
(default yes) and rebuilds the five panes around it. Before it builds, it checks that the
clone is on main, with no staged, unstaged or untracked changes (git status --porcelain)
and not behind its last-fetched origin/main; otherwise it names what it found and asks
whether to open the console anyway (default no), and without a terminal it refuses.
Claude Code is given the other four clones under ~/GitHub (russetleaf-gitops, -infra,
-wordpress and -llm-summarizer) with --add-dir, so the coordinator can merge non-production
pull requests there with rl-agent-gh, which acts only in the clone it runs in; a missing
clone is skipped with a warning.

Available options:
  -h|--help       Display help
  --no-attach     Build the session and leave it detached
  --dry-run       Print the tmux commands without running them
  --test          Start Claude Code for a trial run: the Agent, CronCreate,
                  ScheduleWakeup, RemoteTrigger and Monitor tools are removed
                  (--disallowedTools) and the scheduler is off
                  (CLAUDE_CODE_DISABLE_CRON=1); RL_CONSOLE_TEST=1 marks the
                  session for the hooks as the console's test session; every
                  project hook still runs. Both builds set RL_CONSOLE=1 in
                  pane 1, which marks it as the console's session
  --new           Start a new Claude Code session without asking
  --resume        Resume the last build's Claude Code session without asking;
                  a --test build resumes only the last --test build's session,
                  and a normal build only the last normal build's
  --any-branch    Skip the check that the clone is on main, clean and up to date
  -C|--repo PATH  The russetleaf-docs clone to work in (default: ~/GitHub/russetleaf-docs)
  -n|--no-color   Turn off text colors (also off when NO_COLOR is set, or the
                  output is not a terminal)
  -v|--verbose    Trace every command

Exit codes:
  0    Success
  64   Invalid option or missing argument
  65   The clone is not on main, has staged, unstaged or untracked changes, or is behind
       origin/main, and the operator did not confirm (or there was no terminal)
  66   --resume found no saved session of the same kind (--test or not),
       or its transcript is gone
  69   tmux or Claude Code (claude) is not installed or not on PATH
       (scripts/workstation/setup-ubuntu.sh installs both)
  78   The repo is not a russetleaf-docs clone with ${CONSOLE_TOOL}, or the installed
       copy's library (~/.local/lib/rl-console/common.sh), or a clone copy's
       (../lib/common.sh beside its folder), is missing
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
# Check, before a new session is built, that the clone is on main, has no staged, unstaged or
# untracked changes (git status --porcelain, untracked files included, since an untracked module
# such as tools/json.py would be imported by the console tool) and is not behind its
# last-fetched origin/main, since panes 2 to 5 and Claude Code's hooks run the clone's checkout
# (quiet-interface decision 7, answered D). Otherwise name what was found and ask whether to
# open the console anyway, default no; without a terminal to ask on, refuse. Nothing is
# fetched: the check compares with the origin/main the clone last fetched
# Globals:
#   any_branch, repo, ERR_CLONE, MAX_CHANGES (read)
# Arguments:
#   None
# Outputs:
#   The findings and the question go to stderr
########################################
function check_clone() {
  local branch changes behind named answer=""
  local -a found=() listed=()

  if [[ "${any_branch}" == "true" ]]; then
    return 0
  fi
  if ! branch="$(git -C "${repo}" rev-parse --abbrev-ref HEAD 2>/dev/null)"; then
    die "${ERR_CLONE}" "${repo} is not a Git clone Git can read; give the russetleaf-docs clone with --repo, or skip the check with --any-branch"
  fi
  if [[ "${branch}" == "HEAD" ]]; then
    branch="a detached HEAD"
  fi
  if [[ "${branch}" != "main" ]]; then
    found+=("the clone is on ${branch}, not main")
  fi
  changes="$(git -C "${repo}" status --porcelain)"
  if [[ -n "${changes}" ]]; then
    mapfile -t listed <<<"${changes}"
    named="$(printf '%s; ' "${listed[@]:0:MAX_CHANGES}")"
    named="${named%; }"
    if [[ ${#listed[@]} -gt ${MAX_CHANGES} ]]; then
      named+="; and $((${#listed[@]} - MAX_CHANGES)) more"
    fi
    found+=("the clone has staged, unstaged or untracked changes (git -C ${repo} status --porcelain): ${named}")
  fi
  if git -C "${repo}" rev-parse --verify --quiet refs/remotes/origin/main >/dev/null; then
    behind="$(git -C "${repo}" rev-list --count HEAD..refs/remotes/origin/main)"
    if [[ "${behind}" != "0" ]]; then
      found+=("the clone is ${behind} commit(s) behind origin/main")
    fi
  else
    found+=("the clone has no origin/main to compare with")
  fi
  if [[ ${#found[@]} -eq 0 ]]; then
    return 0
  fi
  for answer in "${found[@]}"; do
    log_warn "${answer}"
  done
  answer=""
  if [[ ! -t 0 ]]; then
    die "${ERR_CLONE}" "no terminal to ask on; the console opens only on a clone on main, clean and up to date (--any-branch skips the check)"
  fi
  read -r -p "Open the console on ${branch} anyway? [y/N] " answer || true
  case "${answer}" in
    [Yy] | [Yy][Ee][Ss]) ;;
    *) die "${ERR_CLONE}" "not opened; bring the clone to main, clean and up to date, or run with --any-branch" ;;
  esac
}

########################################
# Run a tmux command on the console's own server (tmux -L rl-console), or print it in a dry run
# Globals:
#   dry_run, SOCKET (read)
# Arguments:
#   $@ (required): tmux's arguments
# Outputs:
#   In a dry run, writes the command to stdout
########################################
function tmux_cmd() {
  if [[ "${dry_run}" == "true" ]]; then
    printf 'tmux -L %q' "${SOCKET}"
    printf ' %q' "$@"
    printf '\n'
    return 0
  fi
  tmux -L "${SOCKET}" "$@"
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
  pane_id="$(tmux -L "${SOCKET}" "$@")"
}

########################################
# Attach to the session: switch the client when already inside the console's own server; inside
# another tmux server, attach nested (with TMUX unset, which tmux requires), where that outer
# tmux takes the first Ctrl+b
# Globals:
#   SESSION, SOCKET, TMUX, dry_run (read)
# Arguments:
#   None
########################################
function attach_session() {
  local socket_path="${TMUX:-}"

  socket_path="${socket_path%%,*}"
  if [[ -n "${socket_path}" && "${socket_path##*/}" == "${SOCKET}" ]]; then
    tmux_cmd switch-client -t "=${SESSION}"
  elif [[ -n "${socket_path}" ]]; then
    log_warn "Inside another tmux server: attaching nested; press Ctrl+b twice to reach the console's tmux."
    if [[ "${dry_run}" == "true" ]]; then
      tmux_cmd attach-session -t "=${SESSION}"
    else
      TMUX="" tmux -L "${SOCKET}" attach-session -t "=${SESSION}"
    fi
  else
    tmux_cmd attach-session -t "=${SESSION}"
  fi
}

########################################
# Set the console server's keys and copying: vi keys only (the operator's rule), copy mode's y
# and a mouse drag copying to the Wayland clipboard with wl-copy, and copy-command set to
# wl-copy, so Enter and any other copy-pipe with no command of its own copy there too. Server
# and global options are
# safe here, since the server (tmux -L rl-console) holds only the console
# Globals:
#   COPY_COMMAND (read)
# Arguments:
#   None
########################################
function set_keys() {
  tmux_cmd set-option -g mode-keys vi
  tmux_cmd set-option -g status-keys vi
  # GNOME Terminal ignores OSC 52, so tmux's own clipboard setting would reach no clipboard;
  # copying goes through wl-copy alone
  tmux_cmd set-option -s set-clipboard off
  tmux_cmd set-option -s copy-command "${COPY_COMMAND}"
  tmux_cmd bind-key -T copy-mode-vi v send-keys -X begin-selection
  tmux_cmd bind-key -T copy-mode-vi y send-keys -X copy-pipe-and-cancel "${COPY_COMMAND}"
  tmux_cmd bind-key -T copy-mode-vi C-v send-keys -X rectangle-toggle
  tmux_cmd bind-key -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel "${COPY_COMMAND}"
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
# The file that keeps the last session ID of this kind of build: console-resume-test for a
# --test build, console-resume otherwise
# Globals:
#   test_mode, RESUME_FILE, RESUME_TEST_FILE (read)
# Arguments:
#   None
# Outputs:
#   Writes the path to stdout
########################################
function resume_file() {
  if [[ "${test_mode}" == "true" ]]; then
    printf '%s\n' "${RESUME_TEST_FILE}"
  else
    printf '%s\n' "${RESUME_FILE}"
  fi
}

########################################
# The session ID the last build of this kind (--test or not) saved, when it is one UUID: read
# from the kind's own file, or, when that is missing (a build before the kinds were kept
# apart), from console-session only when its test line matches this build (no line is test=0)
# Globals:
#   test_mode, SESSION_FILE, UUID_RE (read)
# Arguments:
#   None
# Outputs:
#   Writes the ID to stdout, or nothing
########################################
function saved_session_id() {
  local file id="" flag="" want="test=0"

  if [[ "${test_mode}" == "true" ]]; then
    want="test=1"
  fi
  file="$(resume_file)"
  if [[ -r "${file}" ]]; then
    id="$(<"${file}")"
    id="${id%%$'\n'*}"
  elif [[ -r "${SESSION_FILE}" ]]; then
    {
      read -r id || true
      read -r flag || true
    } <"${SESSION_FILE}"
    if [[ "${flag:-test=0}" != "${want}" ]]; then
      id=""
    fi
  fi
  if [[ "${id}" =~ ${UUID_RE} ]]; then
    printf '%s\n' "${id}"
  fi
}

########################################
# Check that Claude Code still holds a session's transcript for the repo, so --resume can load
# it (transcripts are removed after cleanupPeriodDays, 30 days by default)
# Globals:
#   repo, PROJECTS_DIR (read)
# Arguments:
#   $1 (required): Session ID
# Returns:
#   0 when the transcript exists, 1 otherwise
########################################
function transcript_exists() {
  local real

  real="$(cd "${repo}" 2>/dev/null && pwd -P)" || return 1
  [[ -f "${PROJECTS_DIR}/${real//[^A-Za-z0-9]/-}/$1.jsonl" ]]
}

########################################
# Choose between a new Claude Code session and the last build's of the same kind: --new and
# --resume decide; otherwise ask, default yes, when a resumable session exists (without a
# terminal to ask on, the default is taken)
# Globals:
#   resume_choice, dry_run, ERR_NO_SESSION (read)
#   resume_id (set: the session ID to resume, or empty for a new session)
# Arguments:
#   None
# Outputs:
#   The question goes to stderr
########################################
function choose_session() {
  local id answer=""

  resume_id=""
  if [[ "${resume_choice}" == "new" ]]; then
    return 0
  fi
  id="$(saved_session_id)"
  if [[ -z "${id}" ]] || ! transcript_exists "${id}"; then
    if [[ "${resume_choice}" == "resume" ]]; then
      die "${ERR_NO_SESSION}" "nothing to resume: $(resume_file) names no session whose transcript is still in Claude Code's project folder; run without --resume for a new session"
    fi
    return 0
  fi
  if [[ "${resume_choice}" == "ask" ]]; then
    # A dry run asks nothing; it previews a resume only with --resume
    if [[ "${dry_run}" == "true" ]]; then
      return 0
    fi
    if [[ -t 0 ]]; then
      read -r -p "Resume the last console's Claude Code session ${id}? [Y/n] " answer || true
    else
      log_ok "No terminal to ask on; resuming the last console's Claude Code session (the default; --new starts a new one)."
    fi
    case "${answer}" in
      "" | [Yy] | [Yy][Ee][Ss]) ;;
      *) return 0 ;;
    esac
  fi
  resume_id="${id}"
}

########################################
# Save the session ID pane 1 is started with (not in a dry run): in console-session, with a
# second line saying whether the build used --test ("test=1" or "test=0"), so a hook can tell
# the console's trial session from any other; and in the kind's own file (resume_file), for the
# next build of the same kind to offer to resume, so a --test build never replaces the
# coordinator's saved session
# Globals:
#   dry_run, test_mode, STATE_DIR, SESSION_FILE (read)
# Arguments:
#   $1 (required): Session ID
########################################
function save_session_id() {
  local test_flag=0 file

  if [[ "${dry_run}" == "true" ]]; then
    return 0
  fi
  if [[ "${test_mode}" == "true" ]]; then
    test_flag=1
  fi
  mkdir -p "${STATE_DIR}"
  printf '%s\ntest=%s\n' "$1" "${test_flag}" >"${SESSION_FILE}.tmp"
  mv -f "${SESSION_FILE}.tmp" "${SESSION_FILE}"
  file="$(resume_file)"
  printf '%s\n' "$1" >"${file}.tmp"
  mv -f "${file}.tmp" "${file}"
}

########################################
# Build the session: five panes in the work window, then the shell window
# Globals:
#   SESSION, WINDOW, CONSOLE_TOOL, repo, test_mode (read)
#   pane_id (set by tmux_pane)
# Arguments:
#   $1 (optional): Claude Code session ID to resume; empty for a new session
########################################
function build_session() {
  local resume_id="${1:-}"
  local session_id cols lines target claude bottom conversation agents items how pane clone
  local -a claude_cmd

  log_step "Building the tmux session ${SESSION}"
  if [[ -n "${resume_id}" ]]; then
    session_id="${resume_id}"
    how="resumed"
  else
    session_id="$(new_session_id)"
    how="new"
  fi
  read -r cols lines < <(terminal_size)
  target="=${SESSION}:${WINDOW}"

  # RL_CONSOLE=1 in both builds: the hooks treat the session as the console's only with it
  # and the session ID in console-session (quiet-interface decision 9, C)
  claude_cmd=(env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1)
  if [[ "${test_mode}" == "true" ]]; then
    claude_cmd+=(CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1)
  fi
  # A resume keeps the session's ID (a new ID needs --fork-session); --settings and
  # --disallowedTools are passed again, since Claude Code does not restore them on resume
  if [[ -n "${resume_id}" ]]; then
    claude_cmd+=(claude --resume "${session_id}" --settings '{"viewMode":"focus"}')
  else
    claude_cmd+=(claude --session-id "${session_id}" --settings '{"viewMode":"focus"}')
  fi
  # The other four clones, one --add-dir each, new or resumed; Claude Code stops at startup on a
  # path that is not a directory, which would end the session, so a missing clone is skipped
  for clone in "${OTHER_CLONES[@]}"; do
    if [[ -d "${CLONE_DIR}/${clone}" ]]; then
      claude_cmd+=(--add-dir "${CLONE_DIR}/${clone}")
    else
      log_warn "No clone at ${CLONE_DIR}/${clone}; Claude Code is started without it"
    fi
  done
  if [[ "${test_mode}" == "true" ]]; then
    # Kept last; nothing follows it
    claude_cmd+=(--disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor)
  fi

  # 1 claude (the whole window, until it is split)
  tmux_pane "%claude" new-session -d -P -F '#{pane_id}' -s "${SESSION}" -n "${WINDOW}" \
    -c "${repo}" -x "${cols}" -y "${lines}" "${claude_cmd[@]}"
  claude="${pane_id}"
  set_keys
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
  # Panes 2 to 4 only show; keys typed while one is active go nowhere, rather than into its
  # program (copy mode, prefix + [, still works in them). Pane 5 is a viewer that scrolls with
  # its own keys and the mouse wheel, and pane 1 is Claude Code, so both take input
  for pane in "${conversation}" "${bottom}" "${agents}"; do
    tmux_cmd select-pane -d -t "${pane}"
  done

  tmux_cmd new-window -d -t "=${SESSION}:" -n shell -c "${repo}"
  tmux_cmd select-window -t "${target}"
  tmux_cmd select-pane -t "${claude}"
  save_session_id "${session_id}"
  log_ok "Session ${SESSION} built (Claude Code session ${session_id}, ${how})."
}

########################################
# Whether this copy is installed in ~/.local/bin: its folder, with links resolved, is
# ~/.local/bin, with links resolved the same way (so a HOME with a trailing slash or reached
# through a link still matches). Any other copy is a clone's
# Globals:
#   SCRIPT_DIR, HOME (read)
# Arguments:
#   None
# Returns:
#   0 when installed in ~/.local/bin, 1 otherwise
########################################
function is_installed() {
  local bin

  bin="$(cd -P "${HOME}/.local/bin" 2>/dev/null && pwd -P)" || return 1
  [[ "${SCRIPT_DIR}" == "${bin}" ]]
}

########################################
# Whether the options ask for help (-h or --help), skipping the value of -C and --repo
# Arguments:
#   $@ (optional): Options passed to the script
# Returns:
#   0 when they ask for help, 1 otherwise
########################################
function wants_help() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h | --help)
        return 0
        ;;
      -C | --repo)
        shift
        ;;
    esac
    shift || true
  done
  return 1
}

########################################
# Load scripts/lib/common.sh. The copy installed in ~/.local/bin loads only
# ~/.local/lib/rl-console/common.sh; any other copy loads ../lib/common.sh beside its own folder
# (a clone's scripts/lib/common.sh). When the library is missing, --help still prints the usage;
# otherwise the launcher stops with exit code 78. common.sh is not loaded yet, so the error is
# written with printf, in log_error's format without its colors
# Globals:
#   SCRIPT_DIR, HOME, ERR_CONFIG (read)
# Arguments:
#   $@ (optional): Options passed to the script
########################################
function load_library() {
  local parent

  if is_installed; then
    if [[ -f "${HOME}/.local/lib/rl-console/common.sh" ]]; then
      # shellcheck source=../lib/common.sh
      source "${HOME}/.local/lib/rl-console/common.sh"
      return
    fi
    # The message shows the path as the operator writes it; the tilde is text, not a path to expand
    # shellcheck disable=SC2088
    library_missing \
      "~/.local/lib/rl-console/common.sh is missing; run scripts/workstation/setup-ubuntu.sh again from the russetleaf-docs clone to install it" \
      "$@"
  fi
  parent="$(cd -P "${SCRIPT_DIR}/.." && pwd -P)"
  parent="${parent%/}"
  if [[ -f "${parent}/lib/common.sh" ]]; then
    # shellcheck source=../lib/common.sh
    source "${parent}/lib/common.sh"
    return
  fi
  library_missing \
    "${parent}/lib/common.sh is missing; run rl-console as installed in ~/.local/bin by scripts/workstation/setup-ubuntu.sh, or as scripts/workstation/rl-console.sh in a russetleaf-docs clone" \
    "$@"
}

########################################
# Stop because the library is missing: print the usage when the options ask for help, otherwise
# the error, in log_error's format without its colors, and exit 78
# Globals:
#   ERR_CONFIG (read)
# Arguments:
#   $1 (required): The error message
#   $@ (optional): Options passed to the script, after the message
########################################
function library_missing() {
  local message="$1"

  shift
  if wants_help "$@"; then
    usage
    exit 0
  fi
  printf 'error: %s\n' "${message}" >&2
  exit "${ERR_CONFIG}"
}

########################################
# Main function
# Arguments:
#   $@ (optional): Options passed to the script
########################################
function main() {
  init_script
  load_library "$@"
  install_traps
  parse_params "$@"
  init_colors "${no_color}"
  if [[ "${verbose}" == "true" ]]; then
    enable_trace
  fi

  check_requirements
  if [[ "${dry_run}" != "true" ]] && tmux -L "${SOCKET}" has-session -t "=${SESSION}" 2>/dev/null; then
    log_ok "Session ${SESSION} exists; attaching."
  else
    if [[ "${dry_run}" != "true" ]]; then
      check_clone
    fi
    choose_session
    build_session "${resume_id}"
  fi
  if [[ "${attach}" == "true" ]]; then
    attach_session
  fi
}

########################################
# Invoke main function
########################################
main "$@"
