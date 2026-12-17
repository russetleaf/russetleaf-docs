#!/usr/bin/env bats
# shellcheck source-path=SCRIPTDIR
# Stub bodies are single-quoted on purpose: they run later, inside the stub
# shellcheck disable=SC2016
#
# timew-idle.bats
#
# Tests for timew-idle.sh, with stub timew and gdbus commands on an isolated PATH,
# so no real Timewarrior data or desktop session is touched.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

load helpers

IDLE="${SCRIPTS_DIR}/timew-idle.sh"

########################################
# Stub timew (tracking when TIMEW_ACTIVE=1, the tags 1.1 and agents, started at
# TIMEW_START) and gdbus (idle for IDLE_MS milliseconds, or failing when
# IDLE_MS is unset); every timew call is recorded in timew.log
# Globals:
#   BATS_TEST_TMPDIR, BIN (read)
#   XDG_STATE_HOME (set and exported)
# Arguments:
#   None
########################################
function stub_idle_run() {
  local util

  make_isolated_bin
  for util in date mkdir rm; do
    ln -s "$(command -v "${util}")" "${BIN}/${util}"
  done
  stub_script timew "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/timew.log'"'
case "$1 $2" in
  "get dom.active") echo "${TIMEW_ACTIVE:-0}" ;;
  "get dom.active.tag.count") echo 2 ;;
  "get dom.active.tag.1") echo 1.1 ;;
  "get dom.active.tag.2") echo agents ;;
  "get dom.active.start") echo "${TIMEW_START}" ;;
esac
exit 0'
  stub_script gdbus '[[ -n "${IDLE_MS:-}" ]] || exit 1
echo "(uint64 ${IDLE_MS},)"'
  export XDG_STATE_HOME="${BATS_TEST_TMPDIR}/state"
}

@test "--help shows the options and exit codes, and exits 0" {
  run "${IDLE}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: timew-idle.sh"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
}

@test "an unknown option exits 64" {
  run "${IDLE}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
}

@test "--idle-minutes without a whole number exits 64" {
  run "${IDLE}" --idle-minutes soon
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"--idle-minutes needs a whole number"* ]]
}

@test "nothing happens when Timewarrior is not tracking" {
  stub_idle_run
  TIMEW_ACTIVE=0 IDLE_MS=3600000 run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "nothing happens before 15 minutes without input" {
  stub_idle_run
  TIMEW_ACTIVE=1 IDLE_MS=600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
  [ ! -e "${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-stopped" ]
}

@test "after 15 minutes without input it stops at the moment the input stopped and saves the tags" {
  local before after stopped

  stub_idle_run
  before="$(date -d '-20 minutes' +%s)"
  TIMEW_ACTIVE=1 IDLE_MS=1200000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}" --no-color
  after="$(date -d '-20 minutes' +%s)"
  [ "${status}" -eq 0 ]
  # The stop time is 20 minutes before the run, to the second
  stopped="$(sed -n 's/^stop \(.*\) :quiet$/\1/p' "${BATS_TEST_TMPDIR}/timew.log")"
  [ "$(date -d "${stopped}" +%s)" -ge "${before}" ]
  [ "$(date -d "${stopped}" +%s)" -le "${after}" ]
  [ "$(sed -n 2,3p "${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-stopped")" == $'1.1\nagents' ]
  [[ "${output}" == *"Stopped '1.1 agents' at ${stopped}"* ]]
}

@test "an interval with no input since it started is cancelled, and its tags still saved" {
  stub_idle_run
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-30 minutes' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  grep -qx 'cancel :quiet' "${BATS_TEST_TMPDIR}/timew.log"
  grep -qx '1.1' "${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-stopped"
}

@test "nothing happens when no desktop session answers" {
  stub_idle_run
  TIMEW_ACTIVE=1 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "a hold keeps the timer running past 15 minutes without input" {
  stub_idle_run
  run_isolated "${IDLE}" --hold 3h --no-color
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Hold until"* ]]
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "an expired hold is removed, and the timer stops as usual" {
  stub_idle_run
  mkdir -p "${BATS_TEST_TMPDIR}/state/russetleaf"
  date -d '-1 minute' +%s >"${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-hold"
  TIMEW_ACTIVE=1 IDLE_MS=1200000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ ! -e "${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-hold" ]
}

@test "--release ends a hold" {
  stub_idle_run
  run_isolated "${IDLE}" --hold 90m
  run_isolated "${IDLE}" --release
  [ "${status}" -eq 0 ]
  [ ! -e "${BATS_TEST_TMPDIR}/state/russetleaf/timew-idle-hold" ]
}

@test "a hold longer than 12 hours, or without a unit, exits 64" {
  run "${IDLE}" --hold 13h
  [ "${status}" -eq 64 ]
  run "${IDLE}" --hold 3
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"--hold needs a duration"* ]]
}

########################################
# Record a Claude Code session's activity, as tools/claude_activity_hook.py does
# Globals:
#   BATS_TEST_TMPDIR (read)
# Arguments:
#   $1 (required): The session's file name
#   $2 (required): busy or done
#   $3 (required): How long ago, as date -d understands it (for example "-5 minutes")
########################################
function claude_activity() {
  mkdir -p "${BATS_TEST_TMPDIR}/state/russetleaf/claude-activity"
  printf '%s %s\n' "$2" "$(date -d "$3" +%s)" >"${BATS_TEST_TMPDIR}/state/russetleaf/claude-activity/$1"
}

########################################
# Check that the timer was stopped at a time the given moment ago, give or take
# the seconds the run took
# Globals:
#   BATS_TEST_TMPDIR (read)
# Arguments:
#   $1 (required): How long ago, as date -d understands it
#   $2 (required): The same moment, read before the run, in seconds since the epoch
########################################
function assert_stopped_at() {
  local stopped after

  after="$(date -d "$1" +%s)"
  stopped="$(sed -n 's/^stop \(.*\) :quiet$/\1/p' "${BATS_TEST_TMPDIR}/timew.log")"
  [ -n "${stopped}" ]
  [ "$(date -d "${stopped}" +%s)" -ge "$(($2 - 1))" ]
  [ "$(date -d "${stopped}" +%s)" -le "$((after + 1))" ]
}

@test "a busy Claude session keeps the timer running past 15 minutes without input" {
  stub_idle_run
  claude_activity session-a busy '-2 minutes'
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "one busy session keeps the timer running while another is done" {
  stub_idle_run
  claude_activity session-a 'done' '-40 minutes'
  claude_activity session-b busy '-1 minute'
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "the idle time counts from when Claude finished, when that came after the last input" {
  stub_idle_run
  claude_activity session-a 'done' '-5 minutes'
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  run grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
  [ "${status}" -ne 0 ]
}

@test "15 minutes after Claude finished, the timer stops at the moment Claude finished" {
  local before

  stub_idle_run
  claude_activity session-a 'done' '-20 minutes'
  before="$(date -d '-20 minutes' +%s)"
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}" --no-color
  [ "${status}" -eq 0 ]
  assert_stopped_at '-20 minutes' "${before}"
  [[ "${output}" == *"when the input and Claude's work stopped"* ]]
}

@test "the timer stops at the last input when that came after Claude finished" {
  local before

  stub_idle_run
  claude_activity session-a 'done' '-50 minutes'
  before="$(date -d '-20 minutes' +%s)"
  TIMEW_ACTIVE=1 IDLE_MS=1200000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  assert_stopped_at '-20 minutes' "${before}"
}

@test "a busy session not heard from for 30 minutes no longer holds the timer, which stops at its last activity" {
  local before

  stub_idle_run
  claude_activity session-a busy '-45 minutes'
  before="$(date -d '-45 minutes' +%s)"
  TIMEW_ACTIVE=1 IDLE_MS=3600000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  assert_stopped_at '-45 minutes' "${before}"
}

@test "a malformed activity file is ignored" {
  stub_idle_run
  mkdir -p "${BATS_TEST_TMPDIR}/state/russetleaf/claude-activity"
  printf 'busy soon\n' >"${BATS_TEST_TMPDIR}/state/russetleaf/claude-activity/session-a"
  TIMEW_ACTIVE=1 IDLE_MS=1200000 TIMEW_START="$(date -d '-2 hours' +%Y-%m-%dT%H:%M:%S)" run_isolated "${IDLE}"
  [ "${status}" -eq 0 ]
  grep -q '^stop' "${BATS_TEST_TMPDIR}/timew.log"
}
