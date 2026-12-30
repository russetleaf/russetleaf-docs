#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# apt-vendor-updates.sh
#
# Lists the packages from the vendors' apt repositories that setup-ubuntu.sh adds
# (Claude Code, Docker, the GitHub CLI and mise) that have a newer version waiting. Ubuntu's
# unattended upgrades install only Ubuntu's own updates, so these wait for a manual
# `sudo apt upgrade`; this makes them visible instead of installing them, so code
# from an outside vendor reaches the workstation only when the operator chooses. A
# rl-apt-vendor-updates systemd user timer runs it weekly with --notify
# (setup-ubuntu.sh installs it). It reads apt's package lists, which Ubuntu's
# apt-daily timer refreshes, and changes nothing.
#
# See "Local workstation setup" in docs/phase-1-russetleaf-dev/plan.md.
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
  # The packages setup-ubuntu.sh installs from vendors' repositories
  readonly VENDOR_PACKAGES=(claude-code containerd.io docker-buildx-plugin docker-ce docker-ce-cli
    docker-compose-plugin gh mise)

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_USAGE=64 # Invalid option or missing argument

  # Global variables
  no_color="false"
  verbose="false"
  notify="false"
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose, notify (set)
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
      --notify)
        notify="true"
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
Usage: ${SCRIPT_NAME} [-h|--help] [--notify] [-n|--no-color] [-v|--verbose]

Lists the packages from the vendors' apt repositories (Claude Code, Docker, the
GitHub CLI, mise)
that have a newer version waiting, which Ubuntu's unattended upgrades do not
install. It changes nothing; install them with: sudo apt update && sudo apt upgrade

Available options:
  -h|--help       Display help
  --notify        Also show a desktop notification when updates are waiting
  -n|--no-color   Turn off text colors (also off when NO_COLOR is set, or the
                  output is not a terminal)
  -v|--verbose    Trace every command

Exit codes:
  0    Success, whether or not updates are waiting
  64   Invalid option or missing argument
  Any other non-zero code is that of the command that failed.
EOF
}

########################################
# List the vendors' packages with an upgrade waiting
# Globals:
#   VENDOR_PACKAGES, notify (read)
# Arguments:
#   None
# Outputs:
#   Writes each waiting update to stdout
########################################
function list_vendor_updates() {
  local line name version old pkg
  local -a waiting=()

  log_step "Updates waiting in the vendors' apt repositories"
  # A line reads: <name>/<suite> <version> <arch> [upgradable from: <old version>]
  while IFS= read -r line; do
    [[ "${line}" == */*"[upgradable from: "*"]" ]] || continue
    name="${line%%/*}"
    version="${line#* }"
    version="${version%% *}"
    old="${line##*upgradable from: }"
    old="${old%]}"
    for pkg in "${VENDOR_PACKAGES[@]}"; do
      if [[ "${name}" == "${pkg}" ]]; then
        waiting+=("${name} ${old} -> ${version}")
      fi
    done
  done < <(apt list --upgradable 2>/dev/null)

  if [[ "${#waiting[@]}" -eq 0 ]]; then
    log_ok "None: every vendor package is current"
    return 0
  fi
  printf '  %s\n' "${waiting[@]}"
  log_warn "${#waiting[@]} update(s) waiting; install with: sudo apt update && sudo apt upgrade"
  if [[ "${notify}" == "true" ]] && command -v notify-send >/dev/null; then
    notify-send "Vendor updates waiting (${#waiting[@]})" \
      "$(printf '%s\n' "${waiting[@]}")
Install with: sudo apt update && sudo apt upgrade" 2>/dev/null || true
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

  list_vendor_updates
}

########################################
# Invoke main function
########################################
main "$@"
