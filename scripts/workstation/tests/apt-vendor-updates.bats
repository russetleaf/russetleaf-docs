#!/usr/bin/env bats
# shellcheck source-path=SCRIPTDIR
#
# apt-vendor-updates.bats
#
# Tests for apt-vendor-updates.sh, with a stub apt that prints a fixed list of
# upgradable packages and a stub notify-send that records its arguments. Nothing is
# installed or changed.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

# shellcheck source=SCRIPTDIR/../../lib/bats-helpers.bash
source "${BATS_TEST_DIRNAME}/../../lib/bats-helpers.bash"

SCRIPT="${BATS_TEST_DIRNAME}/../apt-vendor-updates.sh"

########################################
# The stubs: apt lists one vendor update and one Ubuntu update, or none with NONE set
# Globals:
#   BATS_TEST_TMPDIR, BIN (read)
# Arguments:
#   None
########################################
function stub_apt() {
  make_isolated_bin
  stub_script apt "echo 'Listing...'
[[ -n \"\${NONE:-}\" ]] && exit 0
echo 'mise/stable 2026.12.5 amd64 [upgradable from: 2026.12.3]'
echo 'zstd/noble-security 1.5.5+dfsg2-2ubuntu0.1 amd64 [upgradable from: 1.5.5+dfsg2-2build1.1]'
echo 'docker-ce/noble 5:29.1.0-1~ubuntu.24.04~noble amd64 [upgradable from: 5:29.0.2-1~ubuntu.24.04~noble]'
echo 'gh/stable 2.84.0 amd64 [upgradable from: 2.83.2]'"
  stub_script notify-send "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/notify.log'"
}

@test "--help shows the options and exit codes, and exits 0" {
  run "${SCRIPT}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: apt-vendor-updates.sh"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
}

@test "an unknown option exits 64" {
  run "${SCRIPT}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
}

@test "only the vendors' packages are listed, with both versions, and nothing is notified" {
  stub_apt
  run_isolated "${SCRIPT}" --no-color
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"mise 2026.12.3 -> 2026.12.5"* ]]
  [[ "${output}" == *"docker-ce 5:29.0.2-1~ubuntu.24.04~noble -> 5:29.1.0-1~ubuntu.24.04~noble"* ]]
  [[ "${output}" == *"gh 2.83.2 -> 2.84.0"* ]]
  [[ "${output}" != *"zstd"* ]]
  [[ "${output}" == *"3 update(s) waiting"* ]]
  [ ! -e "${BATS_TEST_TMPDIR}/notify.log" ]
}

@test "--notify shows a desktop notification naming the updates" {
  stub_apt
  run_isolated "${SCRIPT}" --no-color --notify
  [ "${status}" -eq 0 ]
  grep -q '^Vendor updates waiting (3)' "${BATS_TEST_TMPDIR}/notify.log"
  grep -q 'mise 2026.12.3 -> 2026.12.5' "${BATS_TEST_TMPDIR}/notify.log"
}

@test "with nothing waiting it says so, and --notify stays quiet" {
  stub_apt
  NONE=1 run_isolated "${SCRIPT}" --no-color --notify
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"None: every vendor package is current"* ]]
  [ ! -e "${BATS_TEST_TMPDIR}/notify.log" ]
}
