#!/usr/bin/env bats
# shellcheck source-path=SCRIPTDIR
#
# fresh-ubuntu-test.bats
#
# Tests for fresh-ubuntu-test.sh, run on an isolated PATH with recording stubs for
# every command that would change the machine (apt-get, useradd, sudo, chmod), so
# the end-to-end test's guard is checked without creating a user or installing
# anything. The end-to-end run itself happens only inside a throwaway container.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

# shellcheck source=../../../lib/bats-helpers.bash
source "${BATS_TEST_DIRNAME}/../../../lib/bats-helpers.bash"

FRESH="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)/fresh-ubuntu-test.sh"

########################################
# Make the isolated PATH, with each command that would change the machine
# replaced by a stub that records its call in calls.log and exits 0
# Globals:
#   BATS_TEST_TMPDIR, BIN (read)
#   CALLS (set)
# Arguments:
#   None
########################################
function setup() {
  local cmd

  make_isolated_bin
  CALLS="${BATS_TEST_TMPDIR}/calls.log"
  : >"${CALLS}"
  for cmd in apt-get useradd sudo chmod ufw; do
    stub_script "${cmd}" "printf '%s %s\\n' '${cmd}' \"\$*\" >>'${CALLS}'"
  done
}

########################################
# Skip a test that expects the container guard to refuse, when the tests
# themselves run as root inside a container (where the guard rightly lets the
# script go on)
# Arguments:
#   None
########################################
function skip_in_root_container() {
  if [[ "${EUID}" -eq 0 && -f /.dockerenv ]]; then
    skip "running as root inside a container"
  fi
}

@test "--help shows the options and exit codes, and exits 0" {
  run_isolated "${FRESH}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: fresh-ubuntu-test.sh"* ]]
  [[ "${output}" == *"--no-color"* ]]
  [[ "${output}" == *"--verbose"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
  [[ "${output}" == *"77   Not running as root in a container"* ]]
  [ ! -s "${CALLS}" ]
}

@test "an unknown option exits 64 and changes nothing" {
  run_isolated "${FRESH}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
  [ ! -s "${CALLS}" ]
}

@test "unless run as root inside a container, it refuses with 77 and changes nothing" {
  skip_in_root_container
  run_isolated "${FRESH}"
  [ "${status}" -eq 77 ]
  [[ "${output}" == *"run this only as root inside a throwaway container"* ]]
  [ ! -s "${CALLS}" ]
}

@test "--no-color and --verbose are accepted, and the guard still refuses" {
  skip_in_root_container
  run_isolated "${FRESH}" --no-color --verbose
  [ "${status}" -eq 77 ]
  [[ "${output}" == *"run this only as root inside a throwaway container"* ]]
  [ ! -s "${CALLS}" ]
}
