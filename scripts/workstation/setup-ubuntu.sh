#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set -Eeuo pipefail

# setup-ubuntu.sh
#
# Sets up an Ubuntu 24.04 workstation for RussetLeaf: the base packages, the
# firewall (ufw, blocking incoming connections), a screen lock users cannot turn
# off, no automatic suspend on AC power (so background agents keep running),
# Docker Engine (from Docker's repository, not the snap, with its key's fingerprint
# checked), kind's file-watch limits, no copies of printed documents
# kept by CUPS, ClamAV (Downloads scanned on access, the home folder weekly),
# Claude Code (from Anthropic's repository), mise and direnv with their shell hooks, the Bitwarden CLI and
# desktop app, the GitHub CLI (with mise, and root-owned at /usr/bin/gh from GitHub's
# repository), the workstation account rl-operator that holds the operator's gh
# sign-in, bubblewrap with Ubuntu's AppArmor profile bwrap-userns-restrict loaded
# (for rl-cross-review's confinement and Codex's sandbox), Opengrep, cosign (to check the
# Codex CLI's Sigstore bundle), the Python tools installed with uv, and
# two systemd user timers: a daily `mise install` in each RussetLeaf repo, and a
# weekly notice of updates waiting in the vendors' apt repositories, and the desktop
# reminders kept in reminders/ with rl-first-working-day, the check the budget-review
# reminder runs, in ~/.local/bin, the short command rl-console (a copy of rl-console.sh in
# ~/.local/bin, its library in ~/.local/lib/rl-console), and rl-agent-push, the background agents' push
# command, in ~/.local/bin with its token module beside it, and rl-agent-gh, their
# gh wrapper, with its modules in ~/.local/lib/rl-agent-gh. Safe to
# run again: each step checks or overwrites its own files instead of appending. A
# rerun also upgrades the packages it installs, if newer versions exist.
#
# The per-repo CLI tools (tofu, kubectl, talosctl, ...) are installed later by
# `mise install` in each repo, from the versions pinned in its .mise.toml, and the
# daily timer keeps them in step with the pins Renovate updates.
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
  readonly APT_PACKAGES=(
    git curl wget unzip jq ca-certificates gnupg scdaemon pcscd paperkey exfatprogs yubikey-manager
    libpam-u2f pamu2fcfg
    python3 python3-venv shellcheck shfmt bats direnv wireguard-tools procps vim timewarrior tmux
    ufw dconf-cli
    clamav clamav-daemon clamdscan libnotify-bin wl-clipboard
    libsecret-tools python3-cryptography
    bubblewrap apparmor-profiles apparmor-utils
  )
  readonly DOCKER_PACKAGES=(
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  )
  # Packages that conflict with Docker Engine (Docker's own list for Ubuntu)
  readonly DOCKER_CONFLICTS=(
    docker.io docker-doc docker-compose docker-compose-v2 podman-docker containerd runc
  )
  readonly UV_TOOLS=(pre-commit checkov ruff pip-audit prowler zizmor)
  # The same Vale version as the documentation checks in CI (.github/workflows/doc-checks.yml)
  readonly VALE_VERSION="3.29.0"
  # Pinned to a tested release; mise's aqua registry installs the 2.x release
  # files since 2026-12-28 (improvement I1-9, done)
  readonly OPENGREP_VERSION="2.2.0"
  # cosign checks the Codex CLI's Sigstore bundle before it is installed (rl-cross-review spec,
  # decision 17, answered C); the same version russetleaf-gitops pins in its .mise.toml.
  # mise's aqua registry installs it and verifies the release's checksum.
  readonly COSIGN_VERSION="3.1.7"
  # Ubuntu's AppArmor profile for bubblewrap, from the apparmor-profiles package, which lets
  # /usr/bin/bwrap create user namespaces while Ubuntu 24.04 restricts them for every other
  # program (rl-cross-review spec, decision 18, answered A). The tests point the source at a test file.
  readonly BWRAP_PROFILE_SOURCE="${RL_BWRAP_PROFILE_SOURCE:-/usr/share/apparmor/extra-profiles/bwrap-userns-restrict}"
  readonly BWRAP_PROFILE="/etc/apparmor.d/bwrap-userns-restrict"
  # AppArmor's kernel interface, absent where AppArmor is not running (as in the container
  # fresh-ubuntu-test.sh uses); the tests point this at a test folder
  readonly APPARMOR_FS="${RL_APPARMOR_FS:-/sys/kernel/security/apparmor}"
  # The primary-key fingerprints of the apt repositories' signing keys. A
  # downloaded key with any other fingerprint is removed, and the script stops.
  # Anthropic's, as published in its setup documentation (code.claude.com/docs/en/setup)
  readonly CLAUDE_CODE_KEY_FPR="31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"
  # mise's release key, as published in its installation documentation
  # (mise.jdx.dev/installing-mise.html); its apt repository is signed with the same key
  readonly MISE_KEY_FPR="24853EC9F655CE80B48E6C3A8B81C9D17413A06D"
  # Docker's, pinned from the key served over HTTPS at download.docker.com (the key
  # Docker has signed its repositories with since 2017; its install page no longer
  # prints the fingerprint). A mismatch means a rotated or replaced key: confirm the
  # new key with Docker before changing this value.
  readonly DOCKER_KEY_FPR="9DC858229FC7DD38854AE2D88D81803C0EBFCD88"
  # The GitHub CLI's two keys, both in its one keyring file, in this order, and both
  # published in its Linux installation documentation
  # (github.com/cli/cli/blob/trunk/docs/install_linux.md). The first expired on
  # 2026-09-05 (its expiry read with gpg on 2026-12-30); the second, created
  # 2026-04-07, has none. A change to the keyring stops the script: confirm the new
  # keys on that page before changing these values
  readonly GH_OLD_KEY_FPR="2C6106201985B60E6C7AC87323F3D4EA75716059"
  readonly GH_CURRENT_KEY_FPR="7F38BBB59D064DBCB3D84D725612B36462313325"
  # The root-owned gh from that repository, the only one rl-agent-gh runs (agent merge
  # gate spec, decision 2, answered A, which includes decision 4's control (i))
  readonly GH_SYSTEM_PATH="/usr/bin/gh"
  # The second workstation account that holds the operator's gh sign-in, out of the
  # agents' reach (agent merge gate spec, decision 2, option A), named by the naming
  # standard's rule rl-<role> (the workstation; decision 17, answered A)
  readonly OPERATOR_ACCOUNT="rl-operator"
  readonly OPERATOR_HOME="/home/${OPERATOR_ACCOUNT}"
  # The tests point this at a test folder, to check the screen-lock profile
  readonly DCONF_DIR="${RL_DCONF_DIR:-/etc/dconf}"
  # The screen locks after this many seconds without activity: an hour, longer than
  # CIS's at most 900, by the operator's decision for a home workstation, with the
  # screen locked by hand (Super+L) whenever it is left (decision log, 2026-12-22)
  readonly IDLE_DELAY=3600
  # GNOME's power settings, set for the user running the script: on AC power the
  # workstation never suspends after idle time, so background agents keep running while
  # the screen is locked (decision log, 2026-12-29). The schema's own words: a timeout
  # of "0 means never", and the type "nothing" is GsdPowerActionType's do-nothing value.
  readonly POWER_SCHEMA="org.gnome.settings-daemon.plugins.power"
  readonly KEYRING_DIR="/etc/apt/keyrings"
  readonly SOURCES_DIR="/etc/apt/sources.list.d"
  readonly BASHRC="${HOME}/.bashrc"
  readonly SYSTEMD_USER_DIR="${HOME}/.config/systemd/user"
  # rl-agent-push and its token module, outside every clone (agent push credential spec, item 4)
  readonly LOCAL_BIN_DIR="${HOME}/.local/bin"
  # rl-agent-gh's modules, the only folder it loads them from (agent-merge-gate spec,
  # decision 4): under the home folder in the password database, never HOME, the
  # same source as the wrapper's module_dir(); install_agent_gh builds the path
  readonly AGENT_GH_LIB_SUBDIR=".local/lib/rl-agent-gh"
  # rl-console's library, the folder the installed launcher loads it from
  readonly CONSOLE_LIB_DIR="${HOME}/.local/lib/rl-console"
  # The tests point this at a test file, to check the print-spool setting
  readonly CUPSD_CONF="${RL_CUPSD_CONF:-/etc/cups/cupsd.conf}"
  # The tests point this at a test folder of netplan files
  readonly NETPLAN_DIR="${RL_NETPLAN_DIR:-/etc/netplan}"
  # The tests point this at a fake file, to read clamd's socket from
  readonly CLAMD_CONF="${RL_CLAMD_CONF:-/etc/clamav/clamd.conf}"
  # clamonacc's own configuration, so Ubuntu's clamd.conf (managed by the package)
  # is left as it is
  readonly CLAMONACC_CONF="/etc/clamav/rl-clamonacc.conf"
  readonly CLAMONACC_DROPIN="/etc/systemd/system/clamav-clamonacc.service.d/russetleaf.conf"
  # Where clamonacc moves a file it finds infected (the path Ubuntu's unit uses)
  readonly QUARANTINE_DIR="/root/quarantine"
  # ClamAV's signature databases, which freshclam downloads on the first run; clamd's
  # units start only once they exist. The tests point these at a test folder and wait.
  readonly CLAMAV_DB_DIR="${RL_CLAMAV_DB_DIR:-/var/lib/clamav}"
  readonly CLAMAV_DB_WAIT="${RL_CLAMAV_DB_WAIT:-900}" # seconds
  # The tests point this at a fake file, to check the Ubuntu 24.04 requirement
  readonly OS_RELEASE="${RL_OS_RELEASE:-/etc/os-release}"

  # Exit codes (any other non-zero code is that of a failed command)
  readonly ERR_USAGE=64       # Invalid option
  readonly ERR_BAD_KEY=65     # A downloaded repository key has the wrong fingerprint
  readonly ERR_UNSUPPORTED=69 # Not Ubuntu 24.04
  readonly ERR_CLAMD=70       # clamd.conf names no local socket
  readonly ERR_GH_PATH=71     # gh's package lacks /usr/bin/gh, or it is not root-owned or others can write to it
  readonly ERR_NO_PROFILE=72  # The apparmor-profiles package has no bwrap-userns-restrict profile
  readonly ERR_CLAMAV_DB=75   # freshclam did not download the signatures in time
  readonly ERR_ROOT=77        # Run as root, or no home folder in the password database
  readonly ERR_CONFLICT=78    # Docker snap or conflicting packages installed

  # Global variables
  no_color="false"
  verbose="false"
}

########################################
# Parse script parameters
# Globals:
#   no_color, verbose (set)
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
Usage: ${SCRIPT_NAME} [-h|--help] [-n|--no-color] [-v|--verbose]

Sets up an Ubuntu 24.04 workstation for RussetLeaf: base packages, the firewall
(ufw), a locked screen-lock policy, Docker Engine, kind's file-watch limits, no copies of printed documents kept by CUPS, mise and
direnv, the Bitwarden CLI (bw) and desktop app (snap), the GitHub CLI (gh, also
root-owned at /usr/bin/gh), the account rl-operator for the operator's gh sign-in,
bubblewrap with Ubuntu's AppArmor profile for it, Opengrep, cosign,
and the Python tools (with uv).
Run it as a normal user; it uses sudo where needed. Safe to run again.

Available options:
  -h|--help              Display help
  -n|--no-color          Turn off text colors (also off when NO_COLOR is set,
                         or the output is not a terminal)
  -v|--verbose           Trace every command

Exit codes:
  0    Success
  64   Invalid option
  65   A repository key does not have its expected fingerprint
  69   Not Ubuntu 24.04
  70   ClamAV's clamd.conf names no local socket
  71   The gh package does not install /usr/bin/gh, or it is not owned by root,
       or others can write to it
  72   The apparmor-profiles package has no bwrap-userns-restrict profile
  75   freshclam did not download ClamAV's signatures in time
  77   Run as root, or as a user with no home folder in the password database
  78   The Docker snap or a conflicting package is installed
  Any other non-zero code is that of the command that failed.
EOF
}

########################################
# Check the machine before changing anything
# Globals:
#   DOCKER_CONFLICTS, OS_RELEASE, ERR_* (read)
# Arguments:
#   None
########################################
function preflight() {
  local conflicts=() pkg

  if [[ "${EUID}" -eq 0 ]]; then
    die "${ERR_ROOT}" "run as your normal user, not root (the script uses sudo where needed)"
  fi

  # shellcheck source=/dev/null
  . "${OS_RELEASE}"
  if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
    die "${ERR_UNSUPPORTED}" "this script is for Ubuntu 24.04 (found ${PRETTY_NAME:-an unknown system})"
  fi

  if command -v snap >/dev/null && snap list docker >/dev/null 2>&1; then
    die "${ERR_CONFLICT}" "the Docker snap is installed; remove it first with: sudo snap remove docker"
  fi

  for pkg in "${DOCKER_CONFLICTS[@]}"; do
    if dpkg-query -W -f='${Status}' "${pkg}" 2>/dev/null | grep -q 'install ok installed'; then
      conflicts+=("${pkg}")
    fi
  done
  if [[ ${#conflicts[@]} -gt 0 ]]; then
    die "${ERR_CONFLICT}" "packages that conflict with Docker Engine are installed; remove them first with: sudo apt-get remove ${conflicts[*]}"
  fi

  # Ask for the sudo password once, at the start. Not `sudo -v`: by default it asks
  # for a password unless every sudoers rule for the user is NOPASSWD, even when a
  # NOPASSWD rule would let the commands themselves run without one.
  sudo true
}

########################################
# Run apt-get without interactive prompts
# Arguments:
#   $@ (required): apt-get arguments
########################################
function apt_get() {
  sudo DEBIAN_FRONTEND=noninteractive apt-get "$@"
}

########################################
# Add a line to a file, unless the file already has it
# Arguments:
#   $1 (required): Line to add
#   $2 (required): File
########################################
function append_once() {
  local line="$1" file="$2"

  touch "${file}"
  if ! grep -qxF -- "${line}" "${file}"; then
    printf '%s\n' "${line}" >>"${file}"
  fi
}

########################################
# Add a signed apt repository, after checking that the downloaded key's primary-key
# fingerprint is the expected one. The key and the source list are overwritten, so
# a rerun cannot duplicate them; a key with another fingerprint is removed with its
# source list, and the script stops.
# Globals:
#   ERR_BAD_KEY, KEYRING_DIR, SOURCES_DIR (read)
# Arguments:
#   $1 (required): Name of the source list (without .list)
#   $2 (required): URL of the signing key
#   $3 (required): Key file; a .gpg name is converted from ASCII armor, unless the
#                  key's URL also ends in .gpg (a binary key, saved as it is)
#   $4 (required): The expected primary-key fingerprints, in any order, separated
#                  by spaces (one for a single key); the keyring must hold exactly
#                  these, since its order is not published
#   $5 (required): The deb line
########################################
function add_apt_repo() {
  local name="$1" key_url="$2" key_file="$3" expected="$4" deb_line="$5" found
  local -a expected_fprs found_fprs

  sudo install -m 0755 -d "${KEYRING_DIR}"
  if [[ "${key_file}" == *.gpg && "${key_url}" != *.gpg ]]; then
    curl -fsSL "${key_url}" | gpg --dearmor | sudo tee "${key_file}" >/dev/null
  else
    sudo curl -fsSL "${key_url}" -o "${key_file}"
  fi
  # The fingerprint of each primary key (the fpr record after a pub record), not
  # of its subkeys, sorted, so the keyring's order does not matter; an extra or a
  # missing key still fails the comparison
  mapfile -t found_fprs < <(gpg --show-keys --with-colons "${key_file}" |
    awk -F: '$1 == "pub" { want = 1; next } $1 == "fpr" && want { print $10; want = 0 }' | LC_ALL=C sort)
  read -ra expected_fprs <<<"${expected}"
  mapfile -t expected_fprs < <(printf '%s\n' "${expected_fprs[@]}" | LC_ALL=C sort)
  found="${found_fprs[*]}"
  if [[ "${found}" != "${expected_fprs[*]}" ]]; then
    sudo rm -f "${key_file}" "${SOURCES_DIR}/${name}.list"
    die "${ERR_BAD_KEY}" "the ${name} repository key does not have the expected fingerprint ${expected} (found: ${found:-none}); removed it"
  fi
  sudo chmod a+r "${key_file}"
  printf '%s\n' "${deb_line}" | sudo tee "${SOURCES_DIR}/${name}.list" >/dev/null
}

########################################
# Install the base packages
# Globals:
#   APT_PACKAGES (read)
# Arguments:
#   None
########################################
function install_base_packages() {
  log_step "Base packages"
  apt_get update
  apt_get install -y "${APT_PACKAGES[@]}"
}

########################################
# Turn on the firewall: incoming connections blocked, outgoing allowed (the CIS
# Benchmarks expect a host firewall that denies by default). Replies to the
# workstation's own connections, the WireGuard tunnel's included, still arrive.
# Ports that Docker publishes bypass ufw, so containers publish to 127.0.0.1 only
# (see the plan's workstation configuration).
# Arguments:
#   None
########################################
function set_firewall() {
  log_step "Firewall (ufw): incoming connections blocked"
  sudo ufw default deny incoming
  sudo ufw default allow outgoing
  # --force: enable without asking whether to keep SSH connections open
  sudo ufw --force enable
}

########################################
# Lock the screen after IDLE_DELAY seconds without activity, set for every user in
# the system dconf database and locked there, so a user's own settings cannot turn
# it off or lengthen it (the CIS Benchmarks' GDM screen-lock checks). The files are
# overwritten, so a rerun changes nothing.
# Globals:
#   DCONF_DIR, IDLE_DELAY (read)
# Arguments:
#   None
########################################
function set_screen_lock() {
  local profile="${DCONF_DIR}/profile/user" db_dir="${DCONF_DIR}/db/local.d"

  log_step "Screen lock: after $((IDLE_DELAY / 60)) minutes, and users cannot turn it off"
  sudo install -m 0755 -d "${DCONF_DIR}/profile" "${db_dir}/locks"
  # The user profile reads the user's own settings, then the system database, which
  # holds the locked keys. Ubuntu ships no user profile; an existing one gets the
  # system database added at its end.
  if [[ ! -f "${profile}" ]]; then
    printf '%s\n' 'user-db:user' 'system-db:local' | sudo tee "${profile}" >/dev/null
  elif ! grep -qx 'system-db:local' "${profile}"; then
    printf '%s\n' 'system-db:local' | sudo tee -a "${profile}" >/dev/null
  fi
  printf '%s\n' '# RussetLeaf: lock the screen when the workstation is left (setup-ubuntu.sh)' \
    '[org/gnome/desktop/session]' "idle-delay=uint32 ${IDLE_DELAY}" '' \
    '[org/gnome/desktop/screensaver]' 'lock-enabled=true' 'lock-delay=uint32 0' |
    sudo tee "${db_dir}/00-russetleaf-screen-lock" >/dev/null
  printf '%s\n' '/org/gnome/desktop/session/idle-delay' \
    '/org/gnome/desktop/screensaver/lock-enabled' '/org/gnome/desktop/screensaver/lock-delay' |
    sudo tee "${db_dir}/locks/00-russetleaf-screen-lock" >/dev/null
  sudo dconf update
}

########################################
# Never suspend after idle time on AC power: GNOME's sleep-inactive-ac-timeout set to 0
# ("A value of 0 means never") and sleep-inactive-ac-type to 'nothing', for the user
# running the script, in their own settings. The screen lock above is unchanged, and a
# locked screen does not stop processes. Skipped with a warning where GNOME's power
# schema is not installed (a server or a container). gsettings set overwrites, so a
# rerun changes nothing.
# Globals:
#   POWER_SCHEMA (read)
# Arguments:
#   None
########################################
function set_power_no_idle_suspend() {
  log_step "Power: no automatic suspend on AC power"
  if ! command -v gsettings >/dev/null || ! gsettings list-keys "${POWER_SCHEMA}" >/dev/null 2>&1; then
    log_warn "GNOME's power settings (${POWER_SCHEMA}) are not installed: skipped"
    return 0
  fi
  gsettings set "${POWER_SCHEMA}" sleep-inactive-ac-timeout 0
  gsettings set "${POWER_SCHEMA}" sleep-inactive-ac-type "'nothing'"
}

########################################
# Install Docker Engine from Docker's repository. The user is not added to the
# docker group, which "grants root-level privileges to the user" (Docker's
# post-installation steps): docker and kind run through sudo, so root still needs
# the security key's touch (decision log, 2026-12-27).
# Globals:
#   DOCKER_KEY_FPR, DOCKER_PACKAGES, KEYRING_DIR, VERSION_CODENAME (read)
# Arguments:
#   None
########################################
function install_docker() {
  local arch

  log_step "Docker Engine (from Docker's repository)"
  arch="$(dpkg --print-architecture)"
  # VERSION_CODENAME comes from the os-release file, read in preflight
  add_apt_repo docker https://download.docker.com/linux/ubuntu/gpg "${KEYRING_DIR}/docker.asc" "${DOCKER_KEY_FPR}" \
    "deb [arch=${arch} signed-by=${KEYRING_DIR}/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable"
  apt_get update
  apt_get install -y "${DOCKER_PACKAGES[@]}"
}

########################################
# Raise the file-watch limits kind needs (otherwise pods fail with "too many open
# files")
# Arguments:
#   None
########################################
function set_kind_limits() {
  log_step "File-watch limits for kind"
  printf '%s\n' 'fs.inotify.max_user_watches=524288' 'fs.inotify.max_user_instances=512' |
    sudo tee /etc/sysctl.d/99-kind.conf >/dev/null
  sudo sysctl --system >/dev/null
}

########################################
# Keep no copy of a printed document in the CUPS spool once it has printed. By
# default CUPS keeps each one on disk for a day, and the break-glass kit is
# printed from memory so that it never reaches the disk. Nothing to do where CUPS
# is not installed.
# Globals:
#   CUPSD_CONF (read)
# Arguments:
#   None
########################################
function set_print_spool() {
  log_step "Printing: no copies kept after a document prints"
  if [[ ! -f "${CUPSD_CONF}" ]]; then
    printf 'CUPS is not installed: nothing to change\n'
    return 0
  fi
  if grep -qx 'PreserveJobFiles No' "${CUPSD_CONF}"; then
    printf 'Already set\n'
    return 0
  fi
  sudo sed -i -e '/^[[:space:]]*PreserveJobFiles[[:space:]]/d' -e '/^# RussetLeaf: no copies of printed documents/d' "${CUPSD_CONF}"
  printf '%s\n' '# RussetLeaf: no copies of printed documents (setup-ubuntu.sh)' 'PreserveJobFiles No' |
    sudo tee -a "${CUPSD_CONF}" >/dev/null
  # A container (the CI test) has no running service to restart
  if systemctl is-active --quiet cups 2>/dev/null; then
    sudo systemctl restart cups
  fi
}

########################################
# Make every netplan file readable by root only. NetworkManager keeps its profiles
# there on Ubuntu 24.04, WireGuard keys included (server network setup guide, Part 4,
# step 8), and netplan warns about any file others can read; the installer writes
# 01-network-manager-all.yaml with mode 644. A rerun changes nothing.
# Globals:
#   NETPLAN_DIR (read)
# Arguments:
#   None
########################################
function set_netplan_permissions() {
  local file
  local -a open=()

  log_step "netplan: configuration files readable by root only"
  for file in "${NETPLAN_DIR}"/*.yaml; do
    [[ -e "${file}" ]] || continue
    if [[ -n "$(find "${file}" -perm /077 -print)" ]]; then
      open+=("${file}")
    fi
  done
  if ((${#open[@]} == 0)); then
    printf 'Already set\n'
    return 0
  fi
  sudo chmod 600 "${open[@]}"
  printf 'Set to mode 600: %s\n' "${open[*]}"
}

########################################
# Install Claude Code from Anthropic's signed apt repository (the stable channel),
# after checking that the downloaded key has the published fingerprint. Updates
# arrive with the system's other package updates.
# Globals:
#   CLAUDE_CODE_KEY_FPR, KEYRING_DIR (read)
# Arguments:
#   None
########################################
function install_claude_code() {
  local key_file="${KEYRING_DIR}/claude-code.asc"

  log_step "Claude Code (from Anthropic's signed apt repository)"
  add_apt_repo claude-code https://downloads.claude.ai/keys/claude-code.asc "${key_file}" "${CLAUDE_CODE_KEY_FPR}" \
    "deb [signed-by=${key_file}] https://downloads.claude.ai/claude-code/apt/stable stable main"
  apt_get update
  apt_get install -y claude-code
}

########################################
# Install mise from its signed apt repository, and add the mise and direnv hooks,
# and ~/.local/bin on the PATH, to ~/.bashrc
# Globals:
#   BASHRC, KEYRING_DIR, MISE_KEY_FPR (read)
# Arguments:
#   None
########################################
function install_mise() {
  local arch

  log_step "mise (from its signed apt repository) and the shell hooks"
  arch="$(dpkg --print-architecture)"
  add_apt_repo mise https://mise.jdx.dev/gpg-key.pub "${KEYRING_DIR}/mise-archive-keyring.gpg" "${MISE_KEY_FPR}" \
    "deb [signed-by=${KEYRING_DIR}/mise-archive-keyring.gpg arch=${arch}] https://mise.jdx.dev/deb stable main"
  apt_get update
  apt_get install -y mise

  # Single quotes on purpose: these lines run later, in each new shell
  # shellcheck disable=SC2016
  append_once 'eval "$(mise activate bash)"' "${BASHRC}"
  # shellcheck disable=SC2016
  append_once 'eval "$(direnv hook bash)"' "${BASHRC}"
  # uv installs the Python tools into ~/.local/bin
  # shellcheck disable=SC2016
  append_once '[[ ":${PATH}:" == *":${HOME}/.local/bin:"* ]] || export PATH="${HOME}/.local/bin:${PATH}"' "${BASHRC}"
}

########################################
# Install the Bitwarden CLI (bw) globally with mise, which verifies the release's
# checksum
# Arguments:
#   None
########################################
function install_bitwarden_cli() {
  log_step "The Bitwarden CLI (bw)"
  mise use --global bitwarden@latest
}

########################################
# Install the Bitwarden desktop app, the official snap published by Bitwarden, and
# connect it to the desktop's secret service, as Bitwarden's documentation asks on
# every Linux distribution. Snaps update themselves, so a rerun only checks it.
# Nothing to do where snapd is not running (a container, such as the CI test).
# Arguments:
#   None
########################################
function install_bitwarden_desktop() {
  log_step "The Bitwarden desktop app (snap)"
  if ! command -v snap >/dev/null || ! systemctl is-active --quiet snapd.socket 2>/dev/null; then
    printf 'snapd is not running: skipped (install it later with: sudo snap install bitwarden)\n'
    return 0
  fi
  if snap list bitwarden >/dev/null 2>&1; then
    printf 'Already installed (the snap updates itself)\n'
  else
    sudo snap install bitwarden
  fi
  sudo snap connect bitwarden:password-manager-service
}

########################################
# Install the GitHub CLI (gh) globally with mise, which verifies the release's
# checksum. It is needed before any repo exists (to sign in, and to create the
# organization's repos); each repo can still pin its own version in its .mise.toml.
# Arguments:
#   None
########################################
function install_github_cli() {
  log_step "The GitHub CLI (gh)"
  mise use --global gh@latest
}

########################################
# Install the GitHub CLI root-owned at GH_SYSTEM_PATH, from GitHub's signed apt
# repository, after checking that the downloaded keyring holds the published
# fingerprints; then check that root owns the binary and that no one else can
# write to it. rl-agent-gh runs only this path, so no binary an agent can replace
# sees the App's tokens, and the account OPERATOR_ACCOUNT, which has no mise, runs
# it too (agent merge gate spec, decision 2, answered A, which includes decision 4's
# control (i)). Updates arrive with the system's other package updates, shown
# weekly by apt-vendor-updates.sh.
# Globals:
#   ERR_GH_PATH, GH_CURRENT_KEY_FPR, GH_OLD_KEY_FPR, GH_SYSTEM_PATH, KEYRING_DIR (read)
# Arguments:
#   None
########################################
function install_github_cli_system() {
  local arch key_file="${KEYRING_DIR}/githubcli-archive-keyring.gpg" files owner mode

  log_step "The GitHub CLI at ${GH_SYSTEM_PATH} (from GitHub's signed apt repository, owned by root)"
  arch="$(dpkg --print-architecture)"
  add_apt_repo github-cli https://cli.github.com/packages/githubcli-archive-keyring.gpg "${key_file}" "${GH_OLD_KEY_FPR} ${GH_CURRENT_KEY_FPR}" \
    "deb [arch=${arch} signed-by=${key_file}] https://cli.github.com/packages stable main"
  apt_get update
  apt_get install -y gh

  # GitHub's guide does not name the binary's path, so confirm from the package's
  # own file list that it installs GH_SYSTEM_PATH, the path rl-agent-gh runs
  if ! files="$(dpkg -L gh 2>/dev/null)" || ! grep -Fqx "${GH_SYSTEM_PATH}" <<<"${files}"; then
    die "${ERR_GH_PATH}" "the gh package does not install ${GH_SYSTEM_PATH} (dpkg -L gh does not list it); check the package with: dpkg -L gh"
  fi
  read -r owner mode < <(stat -c '%u %a' "${GH_SYSTEM_PATH}")
  if [[ "${owner}" != 0 ]] || ((8#${mode} & 8#022)); then
    die "${ERR_GH_PATH}" "${GH_SYSTEM_PATH} must be owned by root and writable by no one else (found uid ${owner}, mode ${mode}); reinstall it with: sudo apt-get install --reinstall gh"
  fi
}

########################################
# Create the workstation account OPERATOR_ACCOUNT, which holds the operator's gh
# sign-in out of the agents' reach (agent merge gate spec, decision 2, option A): a
# group of its own and no other (no sudo), a locked password, so it is reached
# only with `sudo -iu` from the operator's own account, and a home folder of mode
# 0750, which the operator's own account, and every agent in it, cannot enter. A
# rerun leaves an existing account as it is, and sets the home folder's mode again.
# The name follows the naming standard's rule rl-<role> (decision 17, answered A).
# Globals:
#   OPERATOR_ACCOUNT, OPERATOR_HOME (read)
# Arguments:
#   None
########################################
function create_operator_account() {
  log_step "The workstation account ${OPERATOR_ACCOUNT} (the operator's gh sign-in)"
  if getent passwd "${OPERATOR_ACCOUNT}" >/dev/null; then
    printf 'Already exists\n'
  else
    sudo useradd --create-home --home-dir "${OPERATOR_HOME}" --shell /bin/bash --user-group "${OPERATOR_ACCOUNT}"
  fi
  sudo chmod 0750 "${OPERATOR_HOME}"
}

########################################
# Install Opengrep (static analysis, the open-source fork of Semgrep) globally with
# mise, which verifies the release's checksum
# Globals:
#   OPENGREP_VERSION (read)
# Arguments:
#   None
########################################
function install_opengrep() {
  log_step "Opengrep ${OPENGREP_VERSION}"
  mise use --global "opengrep@${OPENGREP_VERSION}"
}

########################################
# Install cosign (Sigstore's signature verifier) globally with mise, which verifies the
# release's checksum, so the rl-cross-review setup guide can check the Codex CLI's Sigstore
# bundle before installing it
# Globals:
#   COSIGN_VERSION (read)
# Arguments:
#   None
########################################
function install_cosign() {
  log_step "cosign ${COSIGN_VERSION}"
  mise use --global "aqua:sigstore/cosign@${COSIGN_VERSION}"
}

########################################
# Install and load Ubuntu's AppArmor profile bwrap-userns-restrict, as OpenAI's Codex
# sandboxing page gives for Ubuntu 24.04, so bubblewrap can create the user namespaces
# that Codex's sandbox and rl-cross-review's confinement need without turning the restriction
# (kernel.apparmor_restrict_unprivileged_userns) off for every other program. Where
# AppArmor is not running, the profile is installed but not loaded, with a warning.
# Globals:
#   APPARMOR_FS, BWRAP_PROFILE_SOURCE, BWRAP_PROFILE, ERR_NO_PROFILE (read)
# Arguments:
#   None
########################################
function load_bwrap_apparmor_profile() {
  log_step "AppArmor profile for bubblewrap (bwrap-userns-restrict)"
  if [[ ! -f "${BWRAP_PROFILE_SOURCE}" ]]; then
    die "${ERR_NO_PROFILE}" "${BWRAP_PROFILE_SOURCE} not found; the apparmor-profiles package should install it"
  fi
  sudo install -m 0644 "${BWRAP_PROFILE_SOURCE}" "${BWRAP_PROFILE}"
  if [[ ! -d "${APPARMOR_FS}" ]]; then
    log_warn "AppArmor is not running (no ${APPARMOR_FS}): ${BWRAP_PROFILE} installed, not loaded"
    return 0
  fi
  sudo apparmor_parser -r "${BWRAP_PROFILE}"
}

########################################
# Create Timewarrior's database, and show in the shell prompt which plan step it is
# tracking ("[no timew]" when nothing is), so project time is never left untracked
# Globals:
#   BASHRC (read)
# Arguments:
#   None
########################################
function configure_timewarrior() {
  log_step "Timewarrior's database and the shell prompt"
  # Without a database, timew asks whether to create one; with no terminal input it
  # gives up instead, and :yes answers the question
  if ! timew get dom.active </dev/null >/dev/null 2>&1; then
    timew :yes </dev/null >/dev/null
  fi
  # Single quotes on purpose: these lines run later, in each new shell. timew reads
  # nothing from the terminal there either, so the prompt cannot wait on a question.
  # shellcheck disable=SC2016
  append_once 'rl_timew() { local tag; if [[ "$(timew get dom.active </dev/null 2>/dev/null)" == 1 ]]; then tag="$(timew get dom.active.tag.1 </dev/null 2>/dev/null)"; printf "[%s] " "${tag:-untagged}"; else printf "[no timew] "; fi; }' "${BASHRC}"
  # shellcheck disable=SC2016
  append_once '[[ "${PS1}" == *rl_timew* ]] || PS1="\$(rl_timew)${PS1}"' "${BASHRC}"
}

########################################
# Install the systemd user timer that runs timew-idle.sh every minute, so Timewarrior
# stops after 15 minutes without keyboard or mouse input; the unit files are written
# even where no user service manager runs (a container), and enabled where one does
# Globals:
#   SCRIPT_DIR, SYSTEMD_USER_DIR (read)
# Arguments:
#   None
########################################
function install_timew_idle() {
  log_step "Timewarrior's idle stop (systemd user timer rl-timew-idle.timer)"
  mkdir -p "${SYSTEMD_USER_DIR}"
  cat >"${SYSTEMD_USER_DIR}/rl-timew-idle.service" <<UNIT
[Unit]
Description=Stop Timewarrior after 15 minutes without keyboard or mouse input (RussetLeaf)

[Service]
Type=oneshot
ExecStart=${SCRIPT_DIR}/timew-idle.sh --no-color
UNIT
  cat >"${SYSTEMD_USER_DIR}/rl-timew-idle.timer" <<UNIT
[Unit]
Description=Check every minute whether Timewarrior should stop for idleness (RussetLeaf)

[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
AccuracySec=10s

[Install]
WantedBy=timers.target
UNIT
  if systemctl --user show-environment >/dev/null 2>&1; then
    systemctl --user daemon-reload
    systemctl --user enable --now rl-timew-idle.timer
  else
    log_warn "no systemd user manager here; rl-timew-idle.timer is written but not enabled"
  fi
}

########################################
# Write a systemd user service and timer pair, and enable the timer where a user
# service manager runs (not in a container)
# Globals:
#   SYSTEMD_USER_DIR (read)
# Arguments:
#   $1 (required): Unit name, without .service or .timer
#   $2 (required): The service's description
#   $3 (required): The service's command line
#   $4 (required): The timer's description
#   $5 (required): The timer's OnCalendar value
########################################
function install_user_timer() {
  local name="$1" service_desc="$2" command="$3" timer_desc="$4" calendar="$5"

  mkdir -p "${SYSTEMD_USER_DIR}"
  printf '%s\n' '[Unit]' "Description=${service_desc}" '' '[Service]' 'Type=oneshot' \
    "ExecStart=${command}" >"${SYSTEMD_USER_DIR}/${name}.service"
  printf '%s\n' '[Unit]' "Description=${timer_desc}" '' '[Timer]' "OnCalendar=${calendar}" \
    'Persistent=true' '' '[Install]' 'WantedBy=timers.target' >"${SYSTEMD_USER_DIR}/${name}.timer"
  if systemctl --user show-environment >/dev/null 2>&1; then
    systemctl --user daemon-reload
    systemctl --user enable --now "${name}.timer"
  else
    log_warn "no systemd user manager here; ${name}.timer is written but not enabled"
  fi
}

########################################
# Install the two update timers: mise-install-repos.sh daily, so each repo's pinned
# tools follow the pins Renovate updates; and apt-vendor-updates.sh weekly, which
# shows a desktop notification when the vendors' apt repositories (Claude Code,
# Docker, mise) have updates waiting, since Ubuntu's unattended upgrades install only
# Ubuntu's own
# Globals:
#   SCRIPT_DIR (read)
# Arguments:
#   None
########################################
function install_update_timers() {
  log_step "Update timers (rl-mise-install.timer, rl-apt-vendor-updates.timer)"
  install_user_timer rl-mise-install \
    "Install the tool versions each RussetLeaf repo pins with mise (RussetLeaf)" \
    "${SCRIPT_DIR}/mise-install-repos.sh --no-color" \
    "Install the RussetLeaf repos' pinned tools every day (RussetLeaf)" \
    "*-*-* 08:00:00 America/New_York"
  install_user_timer rl-apt-vendor-updates \
    "Show the updates waiting in the vendors' apt repositories (RussetLeaf)" \
    "${SCRIPT_DIR}/apt-vendor-updates.sh --no-color --notify" \
    "Check the vendors' apt repositories for updates every Monday (RussetLeaf)" \
    "Mon *-*-* 09:00:00 America/New_York"
}

########################################
# Install the desktop reminders kept in reminders/ (each rl-reminder-<subject>.service
# and .timer, which show a notification with notify-send), and enable each timer where
# a user service manager runs; a rerun overwrites them, so a date changed in the repo
# reaches the workstation
# Globals:
#   SCRIPT_DIR, SYSTEMD_USER_DIR (read)
# Arguments:
#   None
########################################
function install_reminders() {
  local unit
  local -a timers=()

  log_step "Desktop reminders (rl-reminder-*.timer)"
  mkdir -p "${SYSTEMD_USER_DIR}"
  for unit in "${SCRIPT_DIR}"/reminders/rl-reminder-*.{service,timer}; do
    cat "${unit}" >"${SYSTEMD_USER_DIR}/${unit##*/}"
    if [[ "${unit}" == *.timer ]]; then
      timers+=("${unit##*/}")
    fi
  done
  if systemctl --user show-environment >/dev/null 2>&1; then
    systemctl --user daemon-reload
    systemctl --user enable --now "${timers[@]}"
  else
    log_warn "no systemd user manager here; the reminder timers are written but not enabled"
  fi
}

########################################
# Install rl-first-working-day, the check the budget-review reminder's service runs as
# its ExecCondition= (ADR 1072, decision 6): tools/first_working_day.py as
# ~/.local/bin/rl-first-working-day (mode 0555), so the unit names one fixed path
# (%h/.local/bin/rl-first-working-day) outside every clone. A rerun replaces it.
# Globals:
#   LOCAL_BIN_DIR, SCRIPT_DIR (read)
# Arguments:
#   None
########################################
function install_first_working_day() {
  local tools_dir="${SCRIPT_DIR}/../../tools"

  log_step "rl-first-working-day (${LOCAL_BIN_DIR})"
  mkdir -p "${LOCAL_BIN_DIR}"
  install -m 0555 "${tools_dir}/first_working_day.py" "${LOCAL_BIN_DIR}/rl-first-working-day"
}

########################################
# Install the short command rl-console (quiet-interface decision 7, answered D on 2027-01-01):
# this clone's rl-console.sh copied to ~/.local/bin/rl-console (mode 0555) and
# scripts/lib/common.sh to ~/.local/lib/rl-console/ (mode 0444, in a folder left 0555), outside
# every clone, as install_agent_push and install_agent_gh do, so the console opens with the
# reviewed launcher and its check that
# the clone is on main, not one that a branch or an edit in the shared clone changed. A rerun
# replaces both, so a change merged in the repo reaches the workstation. A link left from an
# earlier install is replaced; a file there that is neither a link nor an earlier copy (no
# "# rl-console.sh" header line) is left alone, with a warning.
# Globals:
#   LOCAL_BIN_DIR, CONSOLE_LIB_DIR, SCRIPT_DIR (read)
# Arguments:
#   None
########################################
function install_console_command() {
  local target="${LOCAL_BIN_DIR}/rl-console" line ours="false"

  log_step "rl-console (${target}, ${CONSOLE_LIB_DIR})"
  mkdir -p "${LOCAL_BIN_DIR}"
  # install unlinks the target before it writes, so a link is replaced, never followed
  if [[ -e "${target}" && ! -L "${target}" ]]; then
    while IFS= read -r line; do
      if [[ "${line}" == "# rl-console.sh" ]]; then
        ours="true"
        break
      fi
    done <"${target}"
    if [[ "${ours}" != "true" ]]; then
      log_warn "${target} exists and is neither a link nor an installed rl-console; left as it is"
      return 0
    fi
  fi
  # The library folder is opened for the write and left read-only (0555), as install_agent_gh
  # leaves its own
  if [[ -d "${CONSOLE_LIB_DIR}" ]]; then
    chmod 0755 "${CONSOLE_LIB_DIR}"
  else
    install -d -m 0755 "${CONSOLE_LIB_DIR}"
  fi
  install -m 0444 "${SCRIPT_DIR}/../lib/common.sh" "${CONSOLE_LIB_DIR}/common.sh"
  chmod 0555 "${CONSOLE_LIB_DIR}"
  install -m 0555 "${SCRIPT_DIR}/rl-console.sh" "${target}"
}

########################################
# Install rl-agent-push, the background agents' one push route (agent push
# credential spec, decision 5 A and item 4): tools/agent_push.py as
# ~/.local/bin/rl-agent-push (mode 0555), outside every clone, so an agent runs
# the reviewed copy rather than one it can edit in a worktree, and
# tools/agent_push_token.py beside it (mode 0444), which the command loads from
# its own folder by path. A rerun replaces both files, so a change merged in the
# repo reaches the workstation.
# Globals:
#   LOCAL_BIN_DIR, SCRIPT_DIR (read)
# Arguments:
#   None
########################################
function install_agent_push() {
  local tools_dir="${SCRIPT_DIR}/../../tools"

  log_step "rl-agent-push (${LOCAL_BIN_DIR})"
  mkdir -p "${LOCAL_BIN_DIR}"
  install -m 0555 "${tools_dir}/agent_push.py" "${LOCAL_BIN_DIR}/rl-agent-push"
  install -m 0444 "${tools_dir}/agent_push_token.py" "${LOCAL_BIN_DIR}/agent_push_token.py"
}

########################################
# Install rl-agent-gh, the background agents' gh wrapper (agent-merge-gate spec,
# Approach (d) and decision 4's control (i)): tools/agent_gh.py as
# ~/.local/bin/rl-agent-gh (mode 0555), and the modules it loads,
# agent_push.py and agent_push_token.py, in AGENT_GH_LIB_SUBDIR under the home
# folder in the password database (files 0444, folder 0555), the only place it
# loads them from, so an edited copy in a clone is never loaded. The folder is
# made writable only while a rerun replaces them.
# Globals:
#   AGENT_GH_LIB_SUBDIR, LOCAL_BIN_DIR, SCRIPT_DIR, ERR_* (read)
# Arguments:
#   None
########################################
function install_agent_gh() {
  local tools_dir="${SCRIPT_DIR}/../../tools"
  local pw_home lib_dir module

  # Field 6 of the user's passwd entry, as the wrapper's module_dir() reads it
  # (pwd.getpwuid(os.getuid()).pw_dir); preflight has refused root and sudo
  pw_home="$(getent passwd "$(id -un)" | cut -d: -f6)" || pw_home=""
  if [[ -z "${pw_home}" ]]; then
    die "${ERR_ROOT}" "no home folder for $(id -un) in the password database"
  fi
  lib_dir="${pw_home}/${AGENT_GH_LIB_SUBDIR}"

  log_step "rl-agent-gh (${LOCAL_BIN_DIR}, ${lib_dir})"
  mkdir -p "${LOCAL_BIN_DIR}"
  if [[ -d "${lib_dir}" ]]; then
    chmod 0755 "${lib_dir}"
  else
    install -d -m 0755 "${lib_dir}"
  fi
  for module in agent_push.py agent_push_token.py; do
    install -m 0444 "${tools_dir}/${module}" "${lib_dir}/${module}"
  done
  chmod 0555 "${lib_dir}"
  install -m 0555 "${tools_dir}/agent_gh.py" "${LOCAL_BIN_DIR}/rl-agent-gh"
}

########################################
# Whether ClamAV's main and daily signature databases are in CLAMAV_DB_DIR, as
# clamd's units require (a .cvd or .cld file, or an .inc folder, for each)
# Globals:
#   CLAMAV_DB_DIR (read)
# Arguments:
#   None
# Returns:
#   0 if both are there, 1 otherwise
########################################
function clamav_db_ready() {
  local db

  for db in main daily; do
    if [[ ! -e "${CLAMAV_DB_DIR}/${db}.cvd" && ! -e "${CLAMAV_DB_DIR}/${db}.cld" &&
      ! -e "${CLAMAV_DB_DIR}/${db}.inc" ]]; then
      return 1
    fi
  done
}

########################################
# Wait, up to CLAMAV_DB_WAIT seconds, for freshclam's first download of the
# signatures: until then clamd's units are skipped, and clamonacc would wait for a
# socket that never appears
# Globals:
#   CLAMAV_DB_DIR, CLAMAV_DB_WAIT, ERR_CLAMAV_DB (read)
# Arguments:
#   None
########################################
function wait_for_clamav_db() {
  local waited=0

  if clamav_db_ready; then
    return 0
  fi
  log_step "Waiting for freshclam's first download of the ClamAV signatures (up to $((CLAMAV_DB_WAIT / 60)) minutes)"
  while ! clamav_db_ready; do
    if ((waited >= CLAMAV_DB_WAIT)); then
      die "${ERR_CLAMAV_DB}" "no ClamAV signatures in ${CLAMAV_DB_DIR} after ${CLAMAV_DB_WAIT} seconds; see freshclam's log with: journalctl -u clamav-freshclam --since today; then run this script again"
    fi
    sleep 5
    waited=$((waited + 5))
  done
}

########################################
# Malware scanning with ClamAV (decision log, 2026-12-01): each file at the top level
# of ~/Downloads is scanned when it is accessed (not as it lands), and a malicious one
# is blocked and moved to QUARANTINE_DIR (ClamAV's non-recursive on-access recipe for
# a Downloads folder, OnAccessDisableDDD, through the clamav-clamonacc service Ubuntu
# ships); files in its subfolders are covered only by the weekly scan of the home
# folder, every Monday at 12:00 New York time by a user timer, with a desktop
# notification if anything is found. clamd runs as clamav, which cannot read the home folder, so both scanners
# pass it open files (--fdpass). freshclam's service keeps the signatures current;
# clamd and clamonacc start after its first download.
# Globals:
#   CLAMD_CONF, CLAMONACC_CONF, CLAMONACC_DROPIN, ERR_CLAMD, HOME,
#   QUARANTINE_DIR, SYSTEMD_USER_DIR (read)
# Arguments:
#   None
########################################
function install_clamav() {
  local socket

  log_step "ClamAV: Downloads scanned on access, the home folder weekly"
  socket="$(awk '$1 == "LocalSocket" { print $2 }' "${CLAMD_CONF}" 2>/dev/null || true)"
  if [[ -z "${socket}" ]]; then
    die "${ERR_CLAMD}" "${CLAMD_CONF} names no LocalSocket, which clamonacc and clamdscan need; reconfigure clamd with: sudo dpkg-reconfigure clamav-daemon"
  fi
  mkdir -p "${HOME}/Downloads" "${HOME}/.local/state/russetleaf"
  printf '%s\n' '# RussetLeaf: on-access scanning of Downloads (setup-ubuntu.sh)' \
    "LocalSocket ${socket}" "OnAccessIncludePath ${HOME}/Downloads" \
    'OnAccessExcludeUname clamav' 'OnAccessPrevention yes' 'OnAccessDisableDDD yes' |
    sudo tee "${CLAMONACC_CONF}" >/dev/null
  sudo install -m 0700 -d "${QUARANTINE_DIR}"
  sudo install -m 0755 -d "${CLAMONACC_DROPIN%/*}"
  printf '%s\n' '# RussetLeaf: clamonacc with its own configuration (setup-ubuntu.sh)' '[Service]' 'ExecStart=' \
    "ExecStart=/usr/sbin/clamonacc -F --fdpass --config-file=${CLAMONACC_CONF} --log=/var/log/clamav/clamonacc.log --move=${QUARANTINE_DIR}" |
    sudo tee "${CLAMONACC_DROPIN}" >/dev/null

  mkdir -p "${SYSTEMD_USER_DIR}"
  # $$ is systemd's escape for a literal $, so the shell reads EXIT_STATUS
  cat >"${SYSTEMD_USER_DIR}/rl-clamav-weekly.service" <<'UNIT'
[Unit]
Description=Scan the home folder for malware with ClamAV (RussetLeaf)

[Service]
Type=oneshot
Nice=19
IOSchedulingClass=idle
ExecStart=/usr/bin/clamdscan --multiscan --fdpass --infected --log=%h/.local/state/russetleaf/clamav-weekly.log %h
ExecStopPost=/bin/sh -c 'if [ "$$EXIT_STATUS" = 1 ]; then notify-send --urgency=critical "ClamAV found malware" "See ~/.local/state/russetleaf/clamav-weekly.log"; fi'
UNIT
  cat >"${SYSTEMD_USER_DIR}/rl-clamav-weekly.timer" <<'UNIT'
[Unit]
Description=Scan the home folder for malware every Monday (RussetLeaf)

[Timer]
OnCalendar=Mon *-*-* 12:00:00 America/New_York
Persistent=true

[Install]
WantedBy=timers.target
UNIT

  # A container (the CI test) has no service manager to start the services in
  if [[ -d /run/systemd/system ]]; then
    sudo systemctl daemon-reload
    sudo systemctl enable --now clamav-freshclam.service
    wait_for_clamav_db
    sudo systemctl enable --now clamav-daemon.socket clamav-daemon.service
    # enable --now leaves a running clamonacc as it is; a restart applies a changed
    # drop-in or rl-clamonacc.conf on a later run
    sudo systemctl enable clamav-clamonacc.service
    sudo systemctl restart clamav-clamonacc.service
  else
    log_warn "no systemd here; the ClamAV services are configured but not started"
  fi
  if systemctl --user show-environment >/dev/null 2>&1; then
    systemctl --user daemon-reload
    systemctl --user enable --now rl-clamav-weekly.timer
  else
    log_warn "no systemd user manager here; rl-clamav-weekly.timer is written but not enabled"
  fi
}

########################################
# Install Vale (the prose linter of the documentation style guide) globally with
# mise, which verifies the release's checksum, at the version CI uses
# Globals:
#   VALE_VERSION (read)
# Arguments:
#   None
########################################
function install_vale() {
  log_step "Vale ${VALE_VERSION}"
  mise use --global "vale@${VALE_VERSION}"
}

########################################
# Install uv globally with mise, then the Python tools with uv
# Globals:
#   UV_TOOLS (read)
# Arguments:
#   None
# Outputs:
#   Writes each tool's status to stdout
########################################
function install_python_tools() {
  local tools=("${UV_TOOLS[@]}") tool installed

  log_step "uv and the Python tools"
  # Each repo can still pin its own uv version in its .mise.toml
  mise use --global uv@latest

  installed="$(mise exec -- uv tool list 2>/dev/null || true)"
  for tool in "${tools[@]}"; do
    if grep -q "^${tool} " <<<"${installed}"; then
      printf '%s: already installed\n' "${tool}"
    else
      mise exec -- uv tool install "${tool}"
    fi
  done
}

########################################
# Print the next steps
# Globals:
#   None
# Arguments:
#   None
# Outputs:
#   Writes the next steps to stdout
########################################
function print_next_steps() {
  local first_step="Open a new terminal (or run: source ~/.bashrc)."

  log_step "Done"
  log_ok "The workstation is set up."
  cat <<EOF
Next:
  1. ${first_step}
  2. Check what this script installed with: scripts/workstation/check-tools.sh --system
  3. Later, in each code repo (from step 1.1), run "mise trust" and "mise install" to
     get the tools its .mise.toml pins (the daily rl-mise-install timer keeps them
     current), then check them too with: scripts/workstation/check-tools.sh
EOF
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

  preflight
  install_base_packages
  load_bwrap_apparmor_profile
  set_firewall
  set_screen_lock
  set_power_no_idle_suspend
  install_docker
  set_kind_limits
  set_print_spool
  set_netplan_permissions
  install_clamav
  install_claude_code
  install_mise
  configure_timewarrior
  install_timew_idle
  install_bitwarden_cli
  install_bitwarden_desktop
  install_github_cli
  install_github_cli_system
  create_operator_account
  install_opengrep
  install_cosign
  install_vale
  install_python_tools
  install_update_timers
  install_first_working_day
  install_reminders
  install_console_command
  install_agent_push
  install_agent_gh
  print_next_steps
}

########################################
# Invoke main function
########################################
main "$@"
