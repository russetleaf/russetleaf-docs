#!/usr/bin/env bats
# shellcheck source-path=SCRIPTDIR
#
# rl-console.bats
#
# Tests for rl-console.sh, with a stub tmux on an isolated PATH that records its arguments, so
# no tmux session is created and Claude Code is never started.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

# shellcheck source=../../lib/bats-helpers.bash
source "${BATS_TEST_DIRNAME}/../../lib/bats-helpers.bash"

SCRIPT="${BATS_TEST_DIRNAME}/../rl-console.sh"
SAVED_ID="0b6c1f6e-2d4a-4f3e-9a7b-5c8d9e0f1a2b"

########################################
# Keep every test off the machine's state: the saved session ID and Claude Code's transcripts
# are looked for under the test's own folder, and HOME is the test's own, holding the four
# other clones that pane 1 is given with --add-dir
# Globals:
#   BATS_TEST_TMPDIR (read)
#   XDG_STATE_HOME, CLAUDE_CONFIG_DIR, HOME (set and exported)
#   ADD_DIRS (set: the --add-dir flags expected in pane 1's command)
# Arguments:
#   None
########################################
function setup() {
  local clone

  export XDG_STATE_HOME="${BATS_TEST_TMPDIR}/state"
  export CLAUDE_CONFIG_DIR="${BATS_TEST_TMPDIR}/claude"
  export HOME="${BATS_TEST_TMPDIR}/home"
  ADD_DIRS=""
  for clone in russetleaf-gitops russetleaf-infra russetleaf-wordpress russetleaf-llm-summarizer; do
    mkdir -p "${HOME}/GitHub/${clone}"
    ADD_DIRS+="${ADD_DIRS:+ }--add-dir ${HOME}/GitHub/${clone}"
  done
}

########################################
# Save a session ID as the last build would, and optionally its transcript in Claude Code's
# project folder for the repo
# Globals:
#   REPO, SAVED_ID, XDG_STATE_HOME, CLAUDE_CONFIG_DIR (read)
# Arguments:
#   $1 (optional): "with-transcript" to create the transcript too
########################################
function save_last_session() {
  local real folder

  mkdir -p "${XDG_STATE_HOME}/russetleaf"
  printf '%s\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-session"
  if [[ "${1:-}" == "with-transcript" ]]; then
    real="$(cd "${REPO}" && pwd -P)"
    folder="${CLAUDE_CONFIG_DIR}/projects/${real//[^A-Za-z0-9]/-}"
    mkdir -p "${folder}"
    touch "${folder}/${SAVED_ID}.jsonl"
  fi
}

########################################
# An isolated PATH with a stub tmux and a stub claude (never run: the stub tmux only records
# the command line), mkdir and mv for saving the session ID, a fake repo holding the console
# tool, and the stub's log
# Globals:
#   BATS_TEST_TMPDIR (read)
#   BIN (set by make_isolated_bin)
#   REPO, TMUX_LOG, TMUX_COUNT (set and exported)
# Arguments:
#   $1 (optional): Exit code of the stub's has-session (default: 1, no session)
########################################
function setup_console() {
  local has="${1:-1}" util

  make_isolated_bin
  for util in mkdir mv; do
    ln -s "$(command -v "${util}")" "${BIN}/${util}"
  done
  REPO="${BATS_TEST_TMPDIR}/repo"
  mkdir -p "${REPO}/tools"
  touch "${REPO}/tools/claude_console.py"
  TMUX_LOG="${BATS_TEST_TMPDIR}/tmux.log"
  TMUX_COUNT="${BATS_TEST_TMPDIR}/tmux.count"
  export REPO TMUX_LOG TMUX_COUNT
  stub claude "claude stub"
  # A stub git for the clone check: on main, clean and up to date unless the test sets
  # STUB_GIT_BRANCH, STUB_GIT_CHANGES (a changed tracked file), STUB_GIT_UNTRACKED (an untracked
  # file), STUB_GIT_BEHIND, STUB_GIT_NO_ORIGIN or STUB_GIT_NOT_REPO. It answers only the exact
  # calls the check makes, in the repo given with -C; any other call fails with exit 99 and is
  # named on stderr
  stub_script git "[ -z \"\${STUB_GIT_NOT_REPO:-}\" ] || exit 128
if [ \"\$1\" != -C ] || [ \"\$2\" != \"\${REPO}\" ]; then
  echo \"stub git: unexpected call: \$*\" >&2
  exit 99
fi
shift 2
case \"\$*\" in
  'rev-parse --abbrev-ref HEAD') echo \"\${STUB_GIT_BRANCH:-main}\" ;;
  'rev-parse --verify --quiet refs/remotes/origin/main')
    [ -z \"\${STUB_GIT_NO_ORIGIN:-}\" ] || exit 1
    echo 0123456789abcdef0123456789abcdef01234567
    ;;
  'status --porcelain')
    [ -z \"\${STUB_GIT_CHANGES:-}\" ] || echo ' M tools/claude_console.py'
    [ -z \"\${STUB_GIT_UNTRACKED:-}\" ] || echo '?? tools/json.py'
    ;;
  'rev-list --count HEAD..refs/remotes/origin/main') echo \"\${STUB_GIT_BEHIND:-0}\" ;;
  *)
    echo \"stub git: unexpected call: \$*\" >&2
    exit 99
    ;;
esac
exit 0"
  # The stub logs each call without its leading "-L rl-console", the console's own server; a
  # call that does not start with it is logged with "NOSOCKET " in front. Each command that
  # creates a pane prints a new pane ID, %1, %2 and so on
  stub_script tmux "if [ \"\$1\" = -L ] && [ \"\$2\" = rl-console ]; then
  shift 2
  printf '%s\\n' \"\$*\" >>\"\${TMUX_LOG}\"
else
  printf 'NOSOCKET %s\\n' \"\$*\" >>\"\${TMUX_LOG}\"
fi
case \"\$1\" in
  has-session) exit ${has} ;;
  new-session | split-window)
    n=\$((\$(cat \"\${TMUX_COUNT}\" 2>/dev/null || echo 0) + 1))
    echo \"\${n}\" >\"\${TMUX_COUNT}\"
    echo \"%\${n}\"
    ;;
esac
exit 0"
}

@test "--help shows the options and exit codes, and exits 0" {
  run "${SCRIPT}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: rl-console.sh"* ]]
  [[ "${output}" == *"--no-attach"* ]]
  [[ "${output}" == *"--dry-run"* ]]
  [[ "${output}" == *"--test"* ]]
  [[ "${output}" == *"-C|--repo PATH"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
}

@test "an unknown option exits 64" {
  run "${SCRIPT}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
}

@test "--repo without a path exits 64" {
  run "${SCRIPT}" --repo
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"--repo needs a path"* ]]
}

@test "it exits 69 when tmux is not installed" {
  make_isolated_bin
  run_isolated "${SCRIPT}" --no-attach
  [ "${status}" -eq 69 ]
  [[ "${output}" == *"tmux is not installed"* ]]
}

@test "it exits 69 when Claude Code is not on PATH, before any tmux command" {
  setup_console
  rm "${BIN}/claude"
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 69 ]
  [[ "${output}" == *"Claude Code (claude) is not on PATH"* ]]
  [ ! -s "${TMUX_LOG}" ]
}

@test "it exits 78 when the repo has no console tool" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${BATS_TEST_TMPDIR}"
  [ "${status}" -eq 78 ]
  [[ "${output}" == *"has no tools/claude_console.py"* ]]
  [ ! -s "${TMUX_LOG}" ]
}

@test "an existing session is attached to, and nothing is built" {
  setup_console 0
  run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"exists; attaching"* ]]
  run cat "${TMUX_LOG}"
  [ "${lines[0]}" = "has-session -t =rl-console" ]
  [ "${lines[1]}" = "attach-session -t =rl-console" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "inside the console's own tmux server, an existing session is switched to" {
  setup_console 0
  TMUX="/tmp/tmux-1000/rl-console,1,0" run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  run cat "${TMUX_LOG}"
  [ "${lines[1]}" = "switch-client -t =rl-console" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "inside another tmux server, the console is attached nested on its own server, with a warning" {
  setup_console 0
  TMUX="/tmp/tmux-1000/default,1,0" run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"attaching nested"* ]]
  run cat "${TMUX_LOG}"
  [ "${lines[1]}" = "attach-session -t =rl-console" ]
  [ "${#lines[@]}" -eq 2 ]
}

@test "--no-attach with an existing session does nothing but check it" {
  setup_console 0
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run cat "${TMUX_LOG}"
  [ "${#lines[@]}" -eq 1 ]
}

@test "a new session is built in order: its own server, vi keys, five panes, titles, panes 2 to 4 disabled, shell window" {
  setup_console
  run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  run cat "${TMUX_LOG}"
  [ "${lines[0]}" = "has-session -t =rl-console" ]
  [[ "${lines[1]}" == "new-session -d -P -F #{pane_id} -s rl-console -n work -c ${REPO} -x 200 -y 50 env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 claude --session-id "*" --settings {\"viewMode\":\"focus\"} ${ADD_DIRS}" ]]
  [ "${lines[2]}" = "set-option -g mode-keys vi" ]
  [ "${lines[3]}" = "set-option -g status-keys vi" ]
  [ "${lines[4]}" = "set-option -s set-clipboard off" ]
  [ "${lines[5]}" = "set-option -s copy-command wl-copy" ]
  [ "${lines[6]}" = "bind-key -T copy-mode-vi v send-keys -X begin-selection" ]
  [ "${lines[7]}" = "bind-key -T copy-mode-vi y send-keys -X copy-pipe-and-cancel wl-copy" ]
  [ "${lines[8]}" = "bind-key -T copy-mode-vi C-v send-keys -X rectangle-toggle" ]
  [ "${lines[9]}" = "bind-key -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel wl-copy" ]
  [ "${lines[10]}" = "set-option -w -t =rl-console:work remain-on-exit failed" ]
  [ "${lines[11]}" = "set-option -w -t =rl-console:work pane-border-status top" ]
  [ "${lines[12]}" = "set-option -w -t =rl-console:work pane-border-format  #{@rl_title} " ]
  [ "${lines[13]}" = "set-option -t =rl-console: mouse on" ]
  [ "${lines[14]}" = "split-window -v -d -P -F #{pane_id} -l 40% -t %1 -c ${REPO} watch -t -n 10 python3 tools/claude_console.py decisions" ]
  [[ "${lines[15]}" == "split-window -h -d -P -F #{pane_id} -l 45% -t %1 -c ${REPO} python3 tools/claude_console.py conversation --follow --repo ${REPO} --session "* ]]
  [ "${lines[16]}" = "split-window -h -d -P -F #{pane_id} -l 67% -t %2 -c ${REPO} watch -c -t -n 5 python3 tools/claude_console.py agents --ansi --notify" ]
  [ "${lines[17]}" = "split-window -h -d -P -F #{pane_id} -l 50% -t %4 -c ${REPO} python3 tools/claude_console.py openitems" ]
  [ "${lines[18]}" = "set-option -p -t %5 remain-on-exit on" ]
  [ "${lines[19]}" = "select-pane -t %1 -T 1 claude" ]
  [ "${lines[20]}" = "set-option -p -t %1 @rl_title 1 claude" ]
  [ "${lines[21]}" = "select-pane -t %3 -T 2 conversation" ]
  [ "${lines[23]}" = "select-pane -t %2 -T 3 decisions, approvals and pace" ]
  [ "${lines[25]}" = "select-pane -t %4 -T 4 agents" ]
  [ "${lines[27]}" = "select-pane -t %5 -T 5 open items" ]
  [ "${lines[29]}" = "select-pane -d -t %3" ]
  [ "${lines[30]}" = "select-pane -d -t %2" ]
  [ "${lines[31]}" = "select-pane -d -t %4" ]
  [ "${lines[32]}" = "new-window -d -t =rl-console: -n shell -c ${REPO}" ]
  [ "${lines[33]}" = "select-window -t =rl-console:work" ]
  [ "${lines[34]}" = "select-pane -t %1" ]
  [ "${lines[35]}" = "attach-session -t =rl-console" ]
  [ "${#lines[@]}" -eq 36 ]
}

@test "every tmux call goes to the console's own server (-L rl-console), so its global options reach no other session" {
  setup_console
  run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c '^NOSOCKET ' "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "the check for an existing session and the attach go to the console's own server too" {
  setup_console 0
  run_isolated "${SCRIPT}" -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c '^NOSOCKET ' "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "panes 2 to 4 take no input; pane 1, Claude Code, and pane 5, the viewer, are never disabled" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep '^select-pane -d ' "${TMUX_LOG}"
  [ "${#lines[@]}" -eq 3 ]
  [[ "${output}" != *"-t %1"* ]]
  [[ "${output}" != *"-t %5"* ]]
}

@test "without --test, Claude Code is started with every tool and the scheduler on" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c -e disallowedTools -e CLAUDE_CODE_DISABLE_CRON -e RL_CONSOLE_TEST "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "--test starts Claude Code without the Agent, CronCreate, ScheduleWakeup, RemoteTrigger and Monitor tools and with the scheduler off" {
  setup_console
  run_isolated "${SCRIPT}" --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep '^new-session ' "${TMUX_LOG}"
  [ "${#lines[@]}" -eq 1 ]
  [[ "${lines[0]}" == "new-session -d -P -F #{pane_id} -s rl-console -n work -c ${REPO} -x 200 -y 50 env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1 claude --session-id "*" --settings {\"viewMode\":\"focus\"} ${ADD_DIRS} --disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor" ]]
  # The other panes and the hooks' settings are unchanged: only pane 1's command differs
  run grep -c -e disallowedTools -e CLAUDE_CODE_DISABLE_CRON -e RL_CONSOLE_TEST "${TMUX_LOG}"
  [ "${output}" = "1" ]
}

@test "a normal build sets RL_CONSOLE=1 in pane 1's environment and nowhere else" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -e 'RL_CONSOLE=1' "${TMUX_LOG}"
  [ "${#lines[@]}" -eq 1 ]
  [[ "${lines[0]}" == "new-session "*" env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 claude --session-id "* ]]
}

@test "a --test build sets RL_CONSOLE=1 beside RL_CONSOLE_TEST=1 in pane 1 only" {
  setup_console
  run_isolated "${SCRIPT}" --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -e 'RL_CONSOLE=1' "${TMUX_LOG}"
  [ "${#lines[@]}" -eq 1 ]
  [[ "${lines[0]}" == "new-session "*" env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1 claude --session-id "* ]]
}

@test "pane 1 is given the four other clones with --add-dir, and no other pane is" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c -e '--add-dir' "${TMUX_LOG}"
  [ "${output}" = "1" ]
  run grep -F -e "${ADD_DIRS}" "${TMUX_LOG}"
  [[ "${output}" == "new-session "* ]]
}

@test "a missing clone is skipped with a warning, and the others are still given" {
  setup_console
  rmdir "${HOME}/GitHub/russetleaf-infra"
  run_isolated "${SCRIPT}" --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"warning: No clone at ${HOME}/GitHub/russetleaf-infra; Claude Code is started without it"* ]]
  run grep '^new-session ' "${TMUX_LOG}"
  [[ "${lines[0]}" == *" --add-dir ${HOME}/GitHub/russetleaf-gitops --add-dir ${HOME}/GitHub/russetleaf-wordpress --add-dir ${HOME}/GitHub/russetleaf-llm-summarizer --disallowedTools "* ]]
  [[ "${lines[0]}" != *"russetleaf-infra"* ]]
}

@test "--test with --dry-run prints the restricted command" {
  make_isolated_bin
  run_isolated "${SCRIPT}" --dry-run --test -C /nowhere
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1 claude --session-id "*" --disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor"* ]]
}

@test "the conversation pane follows the session Claude Code is started with" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  claude_id="$(sed -n 's/.* --session-id \([0-9a-f-]*\) .*/\1/p' "${TMUX_LOG}")"
  follow_id="$(sed -n 's/.* conversation .* --session \([0-9a-f-]*\)$/\1/p' "${TMUX_LOG}")"
  [[ "${claude_id}" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]]
  [ "${claude_id}" = "${follow_id}" ]
}

@test "--no-attach builds the session and does not attach" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c -e attach-session -e switch-client "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "--dry-run prints the commands and runs no tmux" {
  make_isolated_bin
  run_isolated "${SCRIPT}" --dry-run -C /nowhere
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"tmux -L rl-console new-session -d -P -F"* ]]
  [[ "${output}" == *"tmux -L rl-console split-window -h -d -P -F"*"-t %agents"*"openitems"* ]]
  [[ "${output}" == *"tmux -L rl-console set-option -w -t =rl-console:work remain-on-exit failed"* ]]
  [[ "${output}" == *"tmux -L rl-console bind-key -T copy-mode-vi y send-keys -X copy-pipe-and-cancel wl-copy"* ]]
  [[ "${output}" == *"tmux -L rl-console select-pane -d -t %agents"* ]]
  [[ "${output}" != *"select-pane -d -t %items"* ]]
  [[ "${output}" == *"tmux -L rl-console attach-session -t =rl-console"* ]]
  [[ "${output}" != *"has-session"* ]]
}

@test "without a terminal, the session is built at the default size even when stty answers" {
  setup_console
  stub stty "40 180"
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null 2>/dev/null
  [ "${status}" -eq 0 ]
  grep -q -- " -x 200 -y 50 " "${TMUX_LOG}"
}

@test "on a terminal, the session is built at the terminal's size" {
  if ! command -v script >/dev/null 2>&1; then
    skip "script (util-linux) is not installed"
  fi
  setup_console
  stub stty "40 180"
  # script gives the launcher a pseudo-terminal on its standard input, output and error
  run script -q -e -c "env PATH='${BIN}' '${BIN}/bash' '${SCRIPT}' --no-attach -C '${REPO}'" /dev/null </dev/null
  [ "${status}" -eq 0 ]
  grep -q -- " -x 180 -y 40 " "${TMUX_LOG}"
}

@test "a build saves the session ID pane 1 is started with" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  claude_id="$(sed -n 's/.* --session-id \([0-9a-f-]*\) .*/\1/p' "${TMUX_LOG}")"
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-session")" = "${claude_id}"$'\n'"test=0" ]
  [[ "${output}" == *"(Claude Code session ${claude_id}, new)"* ]]
}

@test "a build with --test saves test=1 beside the session ID" {
  setup_console
  run_isolated "${SCRIPT}" --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  claude_id="$(sed -n 's/.* --session-id \([0-9a-f-]*\) .*/\1/p' "${TMUX_LOG}")"
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-session")" = "${claude_id}"$'\n'"test=1" ]
}

@test "a dry run saves no session ID" {
  make_isolated_bin
  run_isolated "${SCRIPT}" --dry-run -C /nowhere
  [ "${status}" -eq 0 ]
  [ ! -e "${XDG_STATE_HOME}/russetleaf/console-session" ]
}

@test "with a resumable session and no terminal, the default resumes it: --resume and --settings in pane 1, pane 2 on the same ID" {
  setup_console
  save_last_session with-transcript
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"resuming the last console's Claude Code session"* ]]
  [[ "${output}" == *"(Claude Code session ${SAVED_ID}, resumed)"* ]]
  run grep '^new-session ' "${TMUX_LOG}"
  [[ "${lines[0]}" == *" env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 claude --resume ${SAVED_ID} --settings {\"viewMode\":\"focus\"} ${ADD_DIRS}" ]]
  [[ "${lines[0]}" != *"--session-id"* ]]
  grep -q -- " conversation --follow --repo ${REPO} --session ${SAVED_ID}$" "${TMUX_LOG}"
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-session")" = "${SAVED_ID}"$'\n'"test=0" ]
}

@test "a saved file with its test line is read by its first line" {
  setup_console
  save_last_session with-transcript
  printf '%s\ntest=1\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-session"
  run_isolated "${SCRIPT}" --resume --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  grep -q -- " claude --resume ${SAVED_ID} " "${TMUX_LOG}"
}

@test "--resume with --test passes --disallowedTools again" {
  setup_console
  save_last_session with-transcript
  printf '%s\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-resume-test"
  run_isolated "${SCRIPT}" --resume --test --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep '^new-session ' "${TMUX_LOG}"
  [[ "${lines[0]}" == *" env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1 claude --resume ${SAVED_ID} --settings {\"viewMode\":\"focus\"} ${ADD_DIRS} --disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor" ]]
}

@test "a build saves its session ID for the next build of its own kind only" {
  setup_console
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  claude_id="$(sed -n 's/.* --session-id \([0-9a-f-]*\) .*/\1/p' "${TMUX_LOG}")"
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-resume")" = "${claude_id}" ]
  [ ! -e "${XDG_STATE_HOME}/russetleaf/console-resume-test" ]
}

@test "a --test build leaves the coordinator's saved session in place" {
  setup_console
  save_last_session with-transcript
  printf '%s\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-resume"
  run_isolated "${SCRIPT}" --test --new --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  claude_id="$(sed -n 's/.* --session-id \([0-9a-f-]*\) .*/\1/p' "${TMUX_LOG}")"
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-resume")" = "${SAVED_ID}" ]
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-resume-test")" = "${claude_id}" ]
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-session")" = "${claude_id}"$'\n'"test=1" ]
}

@test "after a --test build, a plain run resumes the coordinator's session, not the trial's" {
  setup_console
  save_last_session with-transcript
  printf '%s\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-resume"
  printf '%s\ntest=1\n' "1a2b3c4d-1111-4222-8333-444455556666" >"${XDG_STATE_HOME}/russetleaf/console-session"
  run_isolated "${SCRIPT}" --resume --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep '^new-session ' "${TMUX_LOG}"
  [[ "${lines[0]}" == *" env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 claude --resume ${SAVED_ID} "* ]]
}

@test "--test never resumes the coordinator's session" {
  setup_console
  save_last_session with-transcript
  printf '%s\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-resume"
  run_isolated "${SCRIPT}" --resume --test --no-attach -C "${REPO}"
  [ "${status}" -eq 66 ]
  [[ "${output}" == *"console-resume-test names no session"* ]]
  [ ! -e "${TMUX_LOG}" ] || ! grep -q '^new-session ' "${TMUX_LOG}"
}

@test "a plain run never resumes a trial session saved before the kinds were kept apart" {
  setup_console
  save_last_session with-transcript
  printf '%s\ntest=1\n' "${SAVED_ID}" >"${XDG_STATE_HOME}/russetleaf/console-session"
  run_isolated "${SCRIPT}" --resume --no-attach -C "${REPO}"
  [ "${status}" -eq 66 ]
}

@test "--new starts a new session even when one can be resumed" {
  setup_console
  save_last_session with-transcript
  run_isolated "${SCRIPT}" --new --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  run grep -c -e "--resume" "${TMUX_LOG}"
  [ "${output}" = "0" ]
  [ "$(cat "${XDG_STATE_HOME}/russetleaf/console-session")" != "${SAVED_ID}" ]
}

@test "a saved ID whose transcript is gone builds a new session without asking" {
  setup_console
  save_last_session
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" != *"resuming"* ]]
  run grep -c -e "--resume" "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "--resume exits 66 when there is nothing to resume, before any pane is built" {
  setup_console
  run_isolated "${SCRIPT}" --resume --no-attach -C "${REPO}"
  [ "${status}" -eq 66 ]
  [[ "${output}" == *"nothing to resume"* ]]
  run grep -c -e "new-session" "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "a saved file that holds no UUID is not resumed" {
  setup_console
  save_last_session with-transcript
  printf 'not-a-uuid\n' >"${XDG_STATE_HOME}/russetleaf/console-session"
  run_isolated "${SCRIPT}" --resume --no-attach -C "${REPO}"
  [ "${status}" -eq 66 ]
}

@test "--new and --resume together exit 64" {
  run "${SCRIPT}" --new --resume
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"cannot be used together"* ]]
}

@test "on a terminal, the question is asked and n starts a new session" {
  if ! command -v script >/dev/null 2>&1; then
    skip "script (util-linux) is not installed"
  fi
  setup_console
  save_last_session with-transcript
  stub stty "40 180"
  # script gives the launcher a pseudo-terminal and types its own standard input into it
  run script -q -e -c "env PATH='${BIN}' '${BIN}/bash' '${SCRIPT}' --no-attach -C '${REPO}'" /dev/null <<<"n"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Resume the last console's Claude Code session ${SAVED_ID}? [Y/n]"* ]]
  run grep -c -e "--resume" "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "on a terminal, Enter takes the default and resumes" {
  if ! command -v script >/dev/null 2>&1; then
    skip "script (util-linux) is not installed"
  fi
  setup_console
  save_last_session with-transcript
  stub stty "40 180"
  run script -q -e -c "env PATH='${BIN}' '${BIN}/bash' '${SCRIPT}' --no-attach -C '${REPO}'" /dev/null <<<""
  [ "${status}" -eq 0 ]
  grep -q -- " claude --resume ${SAVED_ID} " "${TMUX_LOG}"
}

@test "a dry run asks nothing and previews a resume only with --resume" {
  setup_console
  save_last_session with-transcript
  run_isolated "${SCRIPT}" --dry-run -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"claude --session-id "* ]]
  [[ "${output}" != *"--resume"* ]]
  run_isolated "${SCRIPT}" --dry-run --resume -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"claude --resume ${SAVED_ID} "* ]]
  [[ "${output}" == *"(Claude Code session ${SAVED_ID}, resumed)"* ]]
}

@test "run through a link left from an earlier install, it finds the clone's library and builds the session" {
  setup_console
  ln -s "$(command -v readlink)" "${BIN}/readlink"
  mkdir -p "${BATS_TEST_TMPDIR}/link-dir"
  ln -s "${SCRIPT}" "${BATS_TEST_TMPDIR}/link-dir/rl-console"
  run_isolated "${BATS_TEST_TMPDIR}/link-dir/rl-console" --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  grep -q '^new-session ' "${TMUX_LOG}"
}

########################################
# Lay out an installed copy under a temporary HOME: the launcher as
# <home>/.local/bin/rl-console and, unless told not to, the library as
# <home>/.local/lib/rl-console/common.sh, a copy of scripts/lib/common.sh with a line added that
# says it was loaded
# Globals:
#   BATS_TEST_TMPDIR, BATS_TEST_DIRNAME, SCRIPT (read)
#   TEST_HOME (set: the temporary HOME)
#   INSTALLED (set: the installed launcher's path)
# Arguments:
#   $1 (optional): "no-library" to leave the library out
########################################
function install_layout() {
  TEST_HOME="${BATS_TEST_TMPDIR}/home"
  mkdir -p "${TEST_HOME}/.local/bin"
  cp "${SCRIPT}" "${TEST_HOME}/.local/bin/rl-console"
  chmod 0555 "${TEST_HOME}/.local/bin/rl-console"
  INSTALLED="${TEST_HOME}/.local/bin/rl-console"
  if [[ "${1:-}" != "no-library" ]]; then
    mkdir -p "${TEST_HOME}/.local/lib/rl-console"
    {
      cat "${BATS_TEST_DIRNAME}/../../lib/common.sh"
      printf '%s\n' "printf 'installed library loaded\\n' >&2"
    } >"${TEST_HOME}/.local/lib/rl-console/common.sh"
  fi
}

@test "a copy installed in ~/.local/bin loads the installed library, in a dry run" {
  setup_console
  install_layout
  HOME="${TEST_HOME}" run_isolated "${INSTALLED}" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"installed library loaded"* ]]
  [[ "${output}" == *"new-session"* ]]
}

@test "a HOME with a trailing slash still finds the installed copy" {
  setup_console
  install_layout
  HOME="${TEST_HOME}/" run_isolated "${INSTALLED}" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"installed library loaded"* ]]
}

@test "a HOME that is itself a Git clone (dotfiles) still loads the installed library" {
  setup_console
  install_layout
  mkdir -p "${TEST_HOME}/.git"
  HOME="${TEST_HOME}" run_isolated "${INSTALLED}" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"installed library loaded"* ]]
}

@test "a copy installed in ~/.local/bin without its library exits 78 with the whole error line" {
  setup_console
  install_layout no-library
  HOME="${TEST_HOME}" run_isolated "${INSTALLED}" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 78 ]
  [ "${output}" = "error: ~/.local/lib/rl-console/common.sh is missing; run scripts/workstation/setup-ubuntu.sh again from the russetleaf-docs clone to install it" ]
}

@test "--help works without the library" {
  setup_console
  install_layout no-library
  HOME="${TEST_HOME}" run_isolated "${INSTALLED}" -C "${REPO}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: rl-console"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
}

@test "the value of -C is not read as a request for help" {
  setup_console
  install_layout no-library
  HOME="${TEST_HOME}" run_isolated "${INSTALLED}" -C --help --dry-run
  [ "${status}" -eq 78 ]
}

@test "a copy run from the clone loads the clone's library, not an installed one" {
  setup_console
  install_layout
  HOME="${TEST_HOME}" run_isolated "${SCRIPT}" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 0 ]
  [[ "${output}" != *"installed library loaded"* ]]
}

@test "a copy in a folder outside any clone, with no library beside it, exits 78 with the whole error line" {
  local parent

  setup_console
  install_layout
  mkdir -p "${BATS_TEST_TMPDIR}/elsewhere/bin"
  cp "${SCRIPT}" "${BATS_TEST_TMPDIR}/elsewhere/bin/rl-console"
  parent="$(cd -P "${BATS_TEST_TMPDIR}/elsewhere" && pwd -P)"
  HOME="${TEST_HOME}" run_isolated "${BATS_TEST_TMPDIR}/elsewhere/bin/rl-console" --dry-run --no-attach -C "${REPO}"
  [ "${status}" -eq 78 ]
  [ "${output}" = "error: ${parent}/lib/common.sh is missing; run rl-console as installed in ~/.local/bin by scripts/workstation/setup-ubuntu.sh, or as scripts/workstation/rl-console.sh in a russetleaf-docs clone" ]
}

@test "a clone on another branch, without a terminal, is refused with exit 65 before any pane is built" {
  setup_console
  STUB_GIT_BRANCH="agent/some-task" run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the clone is on agent/some-task, not main"* ]]
  [[ "${output}" == *"no terminal to ask on"* ]]
  run grep -c '^new-session ' "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "a detached HEAD is named as such and refused without a terminal" {
  setup_console
  STUB_GIT_BRANCH="HEAD" run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the clone is on a detached HEAD, not main"* ]]
}

@test "changes to tracked files are refused without a terminal, and named" {
  setup_console
  STUB_GIT_CHANGES=1 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the clone has staged, unstaged or untracked changes (git -C ${REPO} status --porcelain):  M tools/claude_console.py"* ]]
}

@test "an untracked file, such as a module the console tool would import, is refused and named" {
  setup_console
  STUB_GIT_UNTRACKED=1 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"untracked changes (git -C ${REPO} status --porcelain): ?? tools/json.py"* ]]
  run grep -c '^new-session ' "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "more than ten changed files are named up to ten, with a count of the rest" {
  setup_console
  stub_script git "shift 2
case \"\$*\" in
  'rev-parse --abbrev-ref HEAD') echo main ;;
  'rev-parse --verify --quiet refs/remotes/origin/main') echo 0123456789abcdef0123456789abcdef01234567 ;;
  'status --porcelain') for n in 1 2 3 4 5 6 7 8 9 10 11 12; do echo \"?? f\${n}\"; done ;;
  'rev-list --count HEAD..refs/remotes/origin/main') echo 0 ;;
esac"
  run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"?? f1; ?? f2;"*"?? f10; and 2 more"* ]]
  [[ "${output}" != *"?? f11"* ]]
}

@test "a clone behind origin/main is refused without a terminal" {
  setup_console
  STUB_GIT_BEHIND=3 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the clone is 3 commit(s) behind origin/main"* ]]
}

@test "a clone with no origin/main is refused without a terminal" {
  setup_console
  STUB_GIT_NO_ORIGIN=1 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the clone has no origin/main to compare with"* ]]
}

@test "a folder Git cannot read is refused with exit 65" {
  setup_console
  STUB_GIT_NOT_REPO=1 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"is not a Git clone Git can read"* ]]
}

@test "every finding is named together" {
  setup_console
  STUB_GIT_BRANCH="agent/x" STUB_GIT_CHANGES=1 STUB_GIT_BEHIND=2 run_isolated "${SCRIPT}" --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"not main"* ]]
  [[ "${output}" == *"staged, unstaged or untracked changes"* ]]
  [[ "${output}" == *"2 commit(s) behind"* ]]
}

@test "--any-branch skips the check and builds the session" {
  setup_console
  STUB_GIT_BRANCH="agent/x" STUB_GIT_CHANGES=1 run_isolated "${SCRIPT}" --any-branch --no-attach -C "${REPO}" </dev/null
  [ "${status}" -eq 0 ]
  [[ "${output}" != *"not main"* ]]
  grep -q '^new-session ' "${TMUX_LOG}"
}

@test "an existing session is attached to without checking the clone" {
  setup_console 0
  STUB_GIT_BRANCH="agent/x" run_isolated "${SCRIPT}" -C "${REPO}" </dev/null
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"exists; attaching"* ]]
}

@test "a dry run does not check the clone" {
  setup_console
  STUB_GIT_BRANCH="agent/x" run_isolated "${SCRIPT}" --dry-run -C "${REPO}" </dev/null
  [ "${status}" -eq 0 ]
  [[ "${output}" != *"not main"* ]]
}

@test "on a terminal, the clone question defaults to no: Enter refuses with exit 65" {
  if ! command -v script >/dev/null 2>&1; then
    skip "script (util-linux) is not installed"
  fi
  setup_console
  stub stty "40 180"
  run script -q -e -c "env PATH='${BIN}' STUB_GIT_BRANCH=agent/x '${BIN}/bash' '${SCRIPT}' --new --no-attach -C '${REPO}'" /dev/null <<<""
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"Open the console on agent/x anyway? [y/N]"* ]]
  run grep -c '^new-session ' "${TMUX_LOG}"
  [ "${output}" = "0" ]
}

@test "on a terminal, y to the clone question builds the session" {
  if ! command -v script >/dev/null 2>&1; then
    skip "script (util-linux) is not installed"
  fi
  setup_console
  stub stty "40 180"
  run script -q -e -c "env PATH='${BIN}' STUB_GIT_BRANCH=agent/x '${BIN}/bash' '${SCRIPT}' --new --no-attach -C '${REPO}'" /dev/null <<<"y"
  [ "${status}" -eq 0 ]
  grep -q '^new-session ' "${TMUX_LOG}"
}
