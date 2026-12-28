#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# mise-install-repos.sh
#
# Runs `mise install` in every RussetLeaf repo cloned under ~/GitHub (each
# russetleaf-* folder with a .mise.toml), so the workstation catches up with the tool
# versions the repos pin, as CI does. A rl-mise-install systemd user timer runs it
# daily at 08:00 (setup-ubuntu.sh installs it), so a Renovate update pulled later in
# the day shows "mise WARN missing: <tool>@<version>" in that repo until the next run,
# or until `mise install` is run there by hand. It never trusts a
# configuration file: a repo whose .mise.toml is not yet trusted is reported, as is
# any failed install, with a desktop notification when one is possible.
#
# See "Tool versions, pinned per repo with mise" in docs/phase-1-russetleaf-dev/plan.md.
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

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_FAILED=1   # mise install failed in at least one repo
  readonly ERR_USAGE=64   # Invalid option or missing argument
  readonly ERR_MISSING=69 # mise is not installed

  # Global variables
  no_color="false"
  verbose="false"
  repos_dir="${HOME}/GitHub"
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose, repos_dir (set)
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
      -n | --no-color)
        no_color="true"
        ;;
      --repos-dir)
        if [[ $# -eq 0 || -z "$1" ]]; then
          die "${ERR_USAGE}" "--repos-dir needs a value (see ${SCRIPT_NAME} --help)"
        fi
        repos_dir="$1"
        shift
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
Usage: ${SCRIPT_NAME} [-h|--help] [--repos-dir DIR] [-n|--no-color] [-v|--verbose]

Runs "mise install" in every russetleaf-* repo under DIR that has a .mise.toml,
so the tools each repo pins are installed. Configuration files are never trusted
by this script; an untrusted one is reported as a failure.

Available options:
  -h|--help        Display help
  --repos-dir DIR  The folder holding the clones (default: ~/GitHub)
  -n|--no-color    Turn off text colors (also off when NO_COLOR is set, or the
                   output is not a terminal)
  -v|--verbose     Trace every command

Exit codes:
  0    Success: every repo's pinned tools are installed
  1    mise install failed in at least one repo (named in the output)
  64   Invalid option or missing argument
  69   mise is not installed
  Any other non-zero code is that of the command that failed.
EOF
}

########################################
# Show a desktop notification, where a desktop session can show one
# Arguments:
#   $1 (required): Title
#   $2 (required): Body
########################################
function notify() {
  if command -v notify-send >/dev/null; then
    notify-send --urgency=critical "$1" "$2" 2>/dev/null || true
  fi
}

########################################
# Run mise install in each repo
# Globals:
#   repos_dir, ERR_FAILED, ERR_MISSING (read)
# Arguments:
#   None
# Outputs:
#   Writes each repo's result to stdout, and failures to stderr
########################################
function install_repo_tools() {
  local config repo found=0
  local -a failed=()

  log_step "mise install in each repo under ${repos_dir}"
  if ! command -v mise >/dev/null; then
    die "${ERR_MISSING}" "mise is not installed (run scripts/workstation/setup-ubuntu.sh)"
  fi
  for config in "${repos_dir}"/russetleaf-*/.mise.toml; do
    [[ -f "${config}" ]] || continue
    found=$((found + 1))
    repo="${config%/.mise.toml}"
    if (cd "${repo}" && mise install); then
      log_ok "${repo##*/}: the pinned tools are installed"
    else
      log_error "${repo##*/}: mise install failed (an untrusted .mise.toml needs: cd ${repo} && mise trust)"
      failed+=("${repo##*/}")
    fi
  done
  if [[ "${found}" -eq 0 ]]; then
    log_warn "no russetleaf-* repo with a .mise.toml under ${repos_dir}"
  fi
  if [[ "${#failed[@]}" -gt 0 ]]; then
    notify "mise install failed" "In: ${failed[*]}. Run ${SCRIPT_DIR}/${SCRIPT_NAME} in a terminal to see why."
    exit "${ERR_FAILED}"
  fi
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

  install_repo_tools
}

########################################
# Invoke main function
########################################
main "$@"
