#!/usr/bin/env bats
# shellcheck source-path=SCRIPTDIR
#
# mise-install-repos.bats
#
# Tests for mise-install-repos.sh, with a stub mise that records the folder it runs
# in, fails where a FAIL_IN file names that folder, and a stub notify-send that
# records its arguments. Nothing is installed.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

# shellcheck source=SCRIPTDIR/../../lib/bats-helpers.bash
source "${BATS_TEST_DIRNAME}/../../lib/bats-helpers.bash"

SCRIPT="${BATS_TEST_DIRNAME}/../mise-install-repos.sh"

########################################
# The repos folder with three clones (two with a .mise.toml) and one other repo,
# and the stubs
# Globals:
#   BATS_TEST_TMPDIR, BIN (read)
#   REPOS (set)
# Arguments:
#   None
########################################
function setup_repos() {
  REPOS="${BATS_TEST_TMPDIR}/GitHub"
  mkdir -p "${REPOS}"/{russetleaf-docs,russetleaf-infra,russetleaf-empty,other-repo}
  touch "${REPOS}/russetleaf-docs/.mise.toml" "${REPOS}/russetleaf-infra/.mise.toml" \
    "${REPOS}/other-repo/.mise.toml"
  make_isolated_bin
  ln -s "$(command -v basename)" "${BIN}/basename"
  stub_script mise "printf '%s %s\\n' \"\${PWD##*/}\" \"\$*\" >>'${BATS_TEST_TMPDIR}/mise.log'
if [[ -f '${BATS_TEST_TMPDIR}/FAIL_IN' ]] && grep -qx \"\${PWD##*/}\" '${BATS_TEST_TMPDIR}/FAIL_IN'; then
  echo 'mise ERROR Config files are not trusted' >&2
  exit 1
fi
exit 0"
  stub_script notify-send "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/notify.log'"
}

@test "--help shows the options and exit codes, and exits 0" {
  run "${SCRIPT}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: mise-install-repos.sh"* ]]
  [[ "${output}" == *"Exit codes:"* ]]
}

@test "an unknown option exits 64" {
  run "${SCRIPT}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
}

@test "--repos-dir without a value exits 64" {
  run "${SCRIPT}" --repos-dir
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"--repos-dir needs a value"* ]]
}

@test "mise install runs in each russetleaf repo with a .mise.toml, and nowhere else" {
  setup_repos
  run_isolated "${SCRIPT}" --no-color --repos-dir "${REPOS}"
  [ "${status}" -eq 0 ]
  [ "$(cat "${BATS_TEST_TMPDIR}/mise.log")" == "$(printf '%s\n' 'russetleaf-docs install' 'russetleaf-infra install')" ]
  [[ "${output}" == *"russetleaf-docs: the pinned tools are installed"* ]]
  [ ! -e "${BATS_TEST_TMPDIR}/notify.log" ]
}

@test "a failed repo is named, the others still run, a notification is shown, and it exits 1" {
  setup_repos
  echo russetleaf-docs >"${BATS_TEST_TMPDIR}/FAIL_IN"
  run_isolated "${SCRIPT}" --no-color --repos-dir "${REPOS}"
  [ "${status}" -eq 1 ]
  [[ "${output}" == *"russetleaf-docs: mise install failed"* ]]
  grep -q '^russetleaf-infra install$' "${BATS_TEST_TMPDIR}/mise.log"
  grep -q 'mise install failed In: russetleaf-docs' "${BATS_TEST_TMPDIR}/notify.log"
}

@test "it never trusts a configuration or answers prompts for the user" {
  setup_repos
  run_isolated "${SCRIPT}" --no-color --repos-dir "${REPOS}"
  [ "${status}" -eq 0 ]
  run grep -E 'trust|--yes|-y' "${BATS_TEST_TMPDIR}/mise.log"
  [ "${status}" -ne 0 ]
}

@test "without mise it exits 69" {
  setup_repos
  rm "${BIN}/mise"
  run_isolated "${SCRIPT}" --no-color --repos-dir "${REPOS}"
  [ "${status}" -eq 69 ]
  [[ "${output}" == *"mise is not installed"* ]]
}

@test "no repo to install in is a warning, not a failure" {
  setup_repos
  run_isolated "${SCRIPT}" --no-color --repos-dir "${BATS_TEST_TMPDIR}/nowhere"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"no russetleaf-* repo with a .mise.toml"* ]]
}
