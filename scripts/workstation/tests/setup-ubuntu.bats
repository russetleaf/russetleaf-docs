#!/usr/bin/env bats
# Stub bodies are single-quoted on purpose: they run later, inside the stub
# shellcheck disable=SC2016
#
# setup-ubuntu.bats
#
# Tests for setup-ubuntu.sh's options, its checks before changing anything, the
# repository key checks, the firewall, the netplan file modes, the print spool,
# the screen lock, the power settings, ClamAV, the Bitwarden desktop step, the
# root-owned GitHub CLI, the account rl-operator, the AppArmor profile for
# bubblewrap, no xdg-dbus-proxy, and cosign's pinned version. They use an isolated
# PATH in which sudo, apt-get, snap and the other commands that change the
# machine are stubs, and test files in place of the system files the script
# reads, so a failing test cannot install anything. The installation itself is tested by fresh-ubuntu-test.sh, in
# CI, except for the snap, which a container cannot install.
#
# This program is licensed under the terms of the GNU General Public License v3.0.

load helpers

# `run !` below needs bats 1.5.0 or later; without this line bats prints warning BW02.
bats_require_minimum_version 1.5.0

########################################
# Make rl-agent-gh's read-only module folder writable again, so bats can remove
# the test's folder
# Globals:
#   BATS_TEST_TMPDIR (read)
# Arguments:
#   None
########################################
function teardown() {
  local lib

  for lib in "${BATS_TEST_TMPDIR}/.local/lib/rl-agent-gh" "${BATS_TEST_TMPDIR}/.local/lib/rl-console"; do
    if [[ -d "${lib}" ]]; then
      chmod u+w "${lib}"
    fi
  done
}

########################################
# Stub every command a full run uses, for an Ubuntu 24.04 machine with snapd. The
# sudo stub only records its arguments, in ${BATS_TEST_TMPDIR}/sudo.log, and keeps
# what each `sudo tee <file>` would write under ${BATS_TEST_TMPDIR}/tee/<file>.
# Globals:
#   BATS_TEST_TMPDIR, BIN (read)
#   PW_HOME (read by the getent stub, when set)
#   HOME, RL_DCONF_DIR, RL_CLAMD_CONF, RL_CLAMAV_DB_DIR, RL_NETPLAN_DIR,
#   RL_CUPSD_CONF (set and exported, so ~/.bashrc, the dconf profile, clamd.conf,
#   the signatures, the netplan files and cupsd.conf are test files; cupsd.conf
#   is not created, as on a machine without CUPS)
# Arguments:
#   None
########################################
function stub_full_run() {
  local util

  make_isolated_bin
  fake_os_release ubuntu 24.04
  for util in awk touch mkdir install chmod cut sort ln; do
    ln -s "$(command -v "${util}")" "${BIN}/${util}"
  done
  # getent: the user's passwd entry, with the test folder as the home folder, or
  # PW_HOME when it is set; the account rl-operator exists only when
  # OPERATOR_EXISTS is set
  stub_script getent "[[ \"\$1\" == passwd ]] || exit 2
if [[ \"\$2\" == rl-operator ]]; then
  [[ -n \"\${OPERATOR_EXISTS:-}\" ]] && echo 'rl-operator:x:1001:1001::/home/rl-operator:/bin/bash'
  exit
fi
printf '%s:x:1000:1000::%s:/bin/bash\\n' \"\$2\" \"\${PW_HOME:-${BATS_TEST_TMPDIR}}\""
  stub_script sudo "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/sudo.log'
if [[ \"\$1\" == tee ]]; then
  [[ \"\$2\" == -a ]] && shift
  mkdir -p \"${BATS_TEST_TMPDIR}/tee\$(dirname \"\$2\")\"
  cat >>\"${BATS_TEST_TMPDIR}/tee\$2\"
fi
exit 0"
  stub_script dpkg-query 'exit 1'
  # dpkg: the architecture, and the gh package's file list, which holds /usr/bin/gh
  # unless GH_FILES gives another list
  stub_script dpkg 'if [[ "$1" == -L ]]; then
  printf "%s\\n" "${GH_FILES-/usr/bin/gh}"
else
  echo amd64
fi'
  stub_script curl 'exit 0'
  # Each repository's key check reads the primary keys' fingerprints from gpg's
  # output (the GitHub CLI's keyring holds two keys, or those GH_FPRS names, in
  # its order); BAD_KEY names a repository whose key has another fingerprint
  stub_script gpg 'if [[ "$1" == "--show-keys" ]]; then
  case "${@: -1}" in
    *claude-code*) fprs=(31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE) ;;
    *docker*) fprs=(9DC858229FC7DD38854AE2D88D81803C0EBFCD88) ;;
    *mise*) fprs=(24853EC9F655CE80B48E6C3A8B81C9D17413A06D) ;;
    *githubcli*) fprs=(${GH_FPRS:-2C6106201985B60E6C7AC87323F3D4EA75716059 7F38BBB59D064DBCB3D84D725612B36462313325}) ;;
  esac
  [[ -n "${BAD_KEY:-}" && "${@: -1}" == *"${BAD_KEY}"* ]] && fprs=(0000000000000000000000000000000000000000)
  for fpr in "${fprs[@]}"; do
    printf "pub:u:4096:1:0:0::::::scESC:\nfpr:::::::::%s:\nsub:u:4096:1:0:0::::::e:\nfpr:::::::::1111111111111111111111111111111111111111:\n" "${fpr}"
  done
fi
exit 0'
  # stat: /usr/bin/gh is owned by root (uid 0) with mode 755, unless GH_STAT gives
  # another "uid mode"
  stub_script stat 'echo "${GH_STAT:-0 755}"'
  # mise: each call is recorded in mise.log
  stub_script mise "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/mise.log'"
  # timew: no database until :yes creates one; each call is recorded in timew.log
  stub_script timew "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/timew.log'
[[ \"\$1\" == :yes || -e '${BATS_TEST_TMPDIR}/timew-db' ]] && touch '${BATS_TEST_TMPDIR}/timew-db' && exit 0
exit 255"
  stub_script systemctl 'exit 0'
  # gsettings: GNOME's power schema is installed unless NO_POWER_SCHEMA is set; each
  # call is recorded in gsettings.log
  stub_script gsettings "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/gsettings.log'
[[ \"\$1\" != list-keys || -z \"\${NO_POWER_SCHEMA:-}\" ]]"
  # snap: the Docker snap is not installed; Bitwarden is when BW_SNAP is set
  stub_script snap '[[ "$1 $2" == "list bitwarden" && -n "${BW_SNAP:-}" ]]'
  export HOME="${BATS_TEST_TMPDIR}"
  export RL_DCONF_DIR="${BATS_TEST_TMPDIR}/dconf"
  printf '%s\n' 'LocalSocket /var/run/clamav/clamd.ctl' 'User clamav' >"${BATS_TEST_TMPDIR}/clamd.conf"
  export RL_CLAMD_CONF="${BATS_TEST_TMPDIR}/clamd.conf"
  mkdir -p "${BATS_TEST_TMPDIR}/clamav"
  touch "${BATS_TEST_TMPDIR}/clamav/main.cvd" "${BATS_TEST_TMPDIR}/clamav/daily.cld"
  export RL_CLAMAV_DB_DIR="${BATS_TEST_TMPDIR}/clamav"
  mkdir -p "${BATS_TEST_TMPDIR}/netplan"
  export RL_NETPLAN_DIR="${BATS_TEST_TMPDIR}/netplan"
  export RL_CUPSD_CONF="${BATS_TEST_TMPDIR}/cupsd.conf"
  # Ubuntu's bubblewrap profile, as the apparmor-profiles package installs it, and
  # AppArmor's kernel interface, present as on a workstation
  printf '%s\n' 'abi <abi/4.0>,' 'profile bwrap /usr/bin/bwrap flags=(unconfined) {' '  userns,' '}' >"${BATS_TEST_TMPDIR}/bwrap-userns-restrict"
  export RL_BWRAP_PROFILE_SOURCE="${BATS_TEST_TMPDIR}/bwrap-userns-restrict"
  mkdir -p "${BATS_TEST_TMPDIR}/apparmor"
  export RL_APPARMOR_FS="${BATS_TEST_TMPDIR}/apparmor"
}

@test "a full run checks every repository key and succeeds" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -q 'tee /etc/apt/sources.list.d/docker.list' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -q 'tee /etc/apt/sources.list.d/mise.list' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -q 'tee /etc/apt/sources.list.d/claude-code.list' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -q 'tee /etc/apt/sources.list.d/github-cli.list' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "gh is installed from GitHub's repository, its binary key saved as it is, and checked as root-owned" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local log="${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /etc/apt/keyrings/githubcli-archive-keyring.gpg' "${log}"
  grep -qx 'chmod a+r /etc/apt/keyrings/githubcli-archive-keyring.gpg' "${log}"
  grep -qx 'deb \[arch=amd64 signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg\] https://cli.github.com/packages stable main' \
    "${BATS_TEST_TMPDIR}/tee/etc/apt/sources.list.d/github-cli.list"
  grep -qx 'DEBIAN_FRONTEND=noninteractive apt-get install -y gh' "${log}"
  # The key is installed before the package, and the package before the account
  [ "$(grep -n 'githubcli-archive-keyring.gpg -o' "${log}" | cut -d: -f1)" -lt "$(grep -n 'install -y gh$' "${log}" | cut -d: -f1)" ]
  [[ "${output}" == *"The GitHub CLI at /usr/bin/gh"* ]]
}

@test "a GitHub CLI keyring without both published keys exits 65 and installs nothing from it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  BAD_KEY=githubcli run_isolated "${SETUP}"
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the github-cli repository key does not have the expected fingerprint 2C6106201985B60E6C7AC87323F3D4EA75716059 7F38BBB59D064DBCB3D84D725612B36462313325"* ]]
  grep -qx 'rm -f /etc/apt/keyrings/githubcli-archive-keyring.gpg /etc/apt/sources.list.d/github-cli.list' "${BATS_TEST_TMPDIR}/sudo.log"
  run grep -q 'install -y gh$' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "the GitHub CLI keyring's two keys are accepted in either order" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_FPRS="2C6106201985B60E6C7AC87323F3D4EA75716059 7F38BBB59D064DBCB3D84D725612B36462313325" run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  GH_FPRS="7F38BBB59D064DBCB3D84D725612B36462313325 2C6106201985B60E6C7AC87323F3D4EA75716059" run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -q 'install -y gh$' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "a GitHub CLI keyring with an extra key exits 65 and installs nothing from it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_FPRS="7F38BBB59D064DBCB3D84D725612B36462313325 2C6106201985B60E6C7AC87323F3D4EA75716059 0000000000000000000000000000000000000000" \
    run_isolated "${SETUP}"
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the github-cli repository key does not have the expected fingerprint"* ]]
  run grep -q 'install -y gh$' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "a GitHub CLI keyring missing one of the two keys exits 65 and installs nothing from it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_FPRS="7F38BBB59D064DBCB3D84D725612B36462313325" run_isolated "${SETUP}"
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"(found: 7F38BBB59D064DBCB3D84D725612B36462313325)"* ]]
  run grep -q 'install -y gh$' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "a gh package that does not install /usr/bin/gh exits 71 before the account is created" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_FILES="/usr/local/bin/gh" run_isolated "${SETUP}"
  [ "${status}" -eq 71 ]
  [[ "${output}" == *"the gh package does not install /usr/bin/gh (dpkg -L gh does not list it)"* ]]
  run grep -q 'useradd' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "a /usr/bin/gh not owned by root exits 71 before the account is created" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_STAT="1000 755" run_isolated "${SETUP}"
  [ "${status}" -eq 71 ]
  [[ "${output}" == *"/usr/bin/gh must be owned by root and writable by no one else (found uid 1000, mode 755)"* ]]
  run grep -q 'useradd' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "a /usr/bin/gh that its group or others can write to exits 71" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  GH_STAT="0 775" run_isolated "${SETUP}"
  [ "${status}" -eq 71 ]
  GH_STAT="0 757" run_isolated "${SETUP}"
  [ "${status}" -eq 71 ]
}

@test "the account rl-operator is created with its own group only, and a home folder others cannot enter" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local log="${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'useradd --create-home --home-dir /home/rl-operator --shell /bin/bash --user-group rl-operator' "${log}"
  grep -qx 'chmod 0750 /home/rl-operator' "${log}"
  # No password is set and no group is added, sudo's least of all
  run grep -qE 'passwd|chpasswd|usermod|--groups|-G ' "${log}"
  [ "${status}" -ne 0 ]
}

@test "an existing rl-operator account is left as it is, and its home folder's mode set again" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  OPERATOR_EXISTS=1 run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  run grep -q 'useradd' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
  grep -qx 'chmod 0750 /home/rl-operator' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "a full run does not add the user to the docker group" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  run grep -q 'usermod' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
  [[ "$(cat "${BATS_TEST_TMPDIR}/sudo.log")" != *"docker ${USER}"* ]]
}

@test "a repository key with another fingerprint exits 65 and is removed with its source list" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  BAD_KEY=docker run_isolated "${SETUP}"
  [ "${status}" -eq 65 ]
  [[ "${output}" == *"the docker repository key does not have the expected fingerprint 9DC858229FC7DD38854AE2D88D81803C0EBFCD88"* ]]
  grep -qx 'rm -f /etc/apt/keyrings/docker.asc /etc/apt/sources.list.d/docker.list' "${BATS_TEST_TMPDIR}/sudo.log"
  # The source list is never written, and nothing is installed from the repository
  run grep -q 'tee /etc/apt/sources.list.d/docker.list' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
  run grep -q 'docker-ce' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "Timewarrior's database is created once, and the prompt shows what it tracks" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx ':yes' "${BATS_TEST_TMPDIR}/timew.log"
  grep -q '^rl_timew() {' "${BATS_TEST_TMPDIR}/.bashrc"
  grep -qxF '[[ "${PS1}" == *rl_timew* ]] || PS1="\$(rl_timew)${PS1}"' "${BATS_TEST_TMPDIR}/.bashrc"
  # A second run finds the database and adds nothing to ~/.bashrc
  cp "${BATS_TEST_TMPDIR}/.bashrc" "${BATS_TEST_TMPDIR}/bashrc.before"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [ "$(grep -cx ':yes' "${BATS_TEST_TMPDIR}/timew.log")" -eq 1 ]
  diff "${BATS_TEST_TMPDIR}/bashrc.before" "${BATS_TEST_TMPDIR}/.bashrc"
}

@test "the Timewarrior idle timer is written and enabled for the user" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/systemctl.log'"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx "ExecStart=${SCRIPTS_DIR}/timew-idle.sh --no-color" "${BATS_TEST_TMPDIR}/.config/systemd/user/rl-timew-idle.service"
  grep -qx 'OnUnitActiveSec=1min' "${BATS_TEST_TMPDIR}/.config/systemd/user/rl-timew-idle.timer"
  grep -qx -- '--user enable --now rl-timew-idle.timer' "${BATS_TEST_TMPDIR}/systemctl.log"
}

@test "the update timers are written and enabled: mise install daily, vendor updates weekly" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/systemctl.log'"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local units="${BATS_TEST_TMPDIR}/.config/systemd/user"
  grep -qx "ExecStart=${SCRIPTS_DIR}/mise-install-repos.sh --no-color" "${units}/rl-mise-install.service"
  grep -qx 'OnCalendar=\*-\*-\* 08:00:00 America/New_York' "${units}/rl-mise-install.timer"
  grep -qx "ExecStart=${SCRIPTS_DIR}/apt-vendor-updates.sh --no-color --notify" "${units}/rl-apt-vendor-updates.service"
  grep -qx 'OnCalendar=Mon \*-\*-\* 09:00:00 America/New_York' "${units}/rl-apt-vendor-updates.timer"
  grep -qx 'Persistent=true' "${units}/rl-apt-vendor-updates.timer"
  grep -qx -- '--user enable --now rl-mise-install.timer' "${BATS_TEST_TMPDIR}/systemctl.log"
  grep -qx -- '--user enable --now rl-apt-vendor-updates.timer' "${BATS_TEST_TMPDIR}/systemctl.log"
}

@test "the desktop reminders in reminders/ are copied unchanged and their timers enabled" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/systemctl.log'"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local units="${BATS_TEST_TMPDIR}/.config/systemd/user" unit timers=""
  for unit in "${SCRIPTS_DIR}"/reminders/rl-reminder-*.{service,timer}; do
    cmp -s "${unit}" "${units}/${unit##*/}"
    if [[ "${unit}" == *.timer ]]; then
      timers+=" ${unit##*/}"
    fi
  done
  [ -n "${timers}" ]
  grep -qx -- "--user enable --now${timers}" "${BATS_TEST_TMPDIR}/systemctl.log"
}

@test "rl-first-working-day is installed read-only in ~/.local/bin for the budget-review reminder" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local dir="${BATS_TEST_TMPDIR}/.local/bin"
  cmp -s "${SCRIPTS_DIR}/../../tools/first_working_day.py" "${dir}/rl-first-working-day"
  [ "$(stat -c %a "${dir}/rl-first-working-day")" = 555 ]
  [ ! -L "${dir}/rl-first-working-day" ]
}

@test "the budget-review reminder fires on weekdays 1 to 7 and shows only on the first working day" {
  local reminders="${SCRIPTS_DIR}/reminders"
  grep -qx 'OnCalendar=Mon..Fri \*-\*-01..07 08:00:00 America/New_York' "${reminders}/rl-reminder-budget-review.timer"
  grep -qx 'ExecCondition=%h/.local/bin/rl-first-working-day' "${reminders}/rl-reminder-budget-review.service"
}

@test "rl-console is installed as a read-only copy in ~/.local/bin, with its library in ~/.local/lib/rl-console" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local bin="${BATS_TEST_TMPDIR}/.local/bin" lib="${BATS_TEST_TMPDIR}/.local/lib/rl-console"
  [ ! -L "${bin}/rl-console" ]
  cmp -s "${SCRIPTS_DIR}/rl-console.sh" "${bin}/rl-console"
  cmp -s "${SCRIPTS_DIR}/../lib/common.sh" "${lib}/common.sh"
  [ "$(stat -c %a "${bin}/rl-console")" = 555 ]
  [ "$(stat -c %a "${lib}/common.sh")" = 444 ]
  [ "$(stat -c %a "${lib}")" = 555 ]
}

@test "a second run replaces rl-console's library and leaves its folder read-only" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local lib="${BATS_TEST_TMPDIR}/.local/lib/rl-console"
  cmp -s "${SCRIPTS_DIR}/../lib/common.sh" "${lib}/common.sh"
  [ "$(stat -c %a "${lib}")" = 555 ]
}

@test "a link to the clone left from an earlier install is replaced by the copy, and a second run replaces the copy" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  local target="${BATS_TEST_TMPDIR}/.local/bin/rl-console"
  mkdir -p "${BATS_TEST_TMPDIR}/.local/bin" "${BATS_TEST_TMPDIR}/old-clone"
  printf 'old\n' >"${BATS_TEST_TMPDIR}/old-clone/rl-console.sh"
  ln -s "${BATS_TEST_TMPDIR}/old-clone/rl-console.sh" "${target}"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [ ! -L "${target}" ]
  cmp -s "${SCRIPTS_DIR}/rl-console.sh" "${target}"
  # The link's target, in the clone, is left as it was
  [ "$(cat "${BATS_TEST_TMPDIR}/old-clone/rl-console.sh")" = "old" ]
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  cmp -s "${SCRIPTS_DIR}/rl-console.sh" "${target}"
  [ "$(stat -c %a "${target}")" = 555 ]
}

@test "a file at ~/.local/bin/rl-console that is neither a link nor an installed copy is left alone, with a warning" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  local target="${BATS_TEST_TMPDIR}/.local/bin/rl-console"
  mkdir -p "${BATS_TEST_TMPDIR}/.local/bin"
  printf 'mine\n' >"${target}"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"exists and is neither a link nor an installed rl-console; left as it is"* ]]
  [ ! -L "${target}" ]
  [ "$(cat "${target}")" = "mine" ]
}

@test "rl-agent-push is installed read-only in ~/.local/bin, with its token module beside it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local dir="${BATS_TEST_TMPDIR}/.local/bin" tools="${SCRIPTS_DIR}/../../tools"
  cmp -s "${tools}/agent_push.py" "${dir}/rl-agent-push"
  cmp -s "${tools}/agent_push_token.py" "${dir}/agent_push_token.py"
  [ "$(stat -c %a "${dir}/rl-agent-push")" = 555 ]
  [ "$(stat -c %a "${dir}/agent_push_token.py")" = 444 ]
  [ ! -L "${dir}/rl-agent-push" ]
  [ ! -e "${BATS_TEST_TMPDIR}/.local/libexec" ]
}

@test "a second run replaces rl-agent-push with the repo's copy" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local dir="${BATS_TEST_TMPDIR}/.local/bin"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  cmp -s "${SCRIPTS_DIR}/../../tools/agent_push.py" "${dir}/rl-agent-push"
  [ "$(stat -c %a "${dir}/rl-agent-push")" = 555 ]
}

@test "rl-agent-gh is installed read-only, with its modules in a read-only folder of their own" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local bin="${BATS_TEST_TMPDIR}/.local/bin" lib="${BATS_TEST_TMPDIR}/.local/lib/rl-agent-gh"
  local tools="${SCRIPTS_DIR}/../../tools"
  cmp -s "${tools}/agent_gh.py" "${bin}/rl-agent-gh"
  cmp -s "${tools}/agent_push.py" "${lib}/agent_push.py"
  cmp -s "${tools}/agent_push_token.py" "${lib}/agent_push_token.py"
  [ "$(stat -c %a "${bin}/rl-agent-gh")" = 555 ]
  [ "$(stat -c %a "${lib}")" = 555 ]
  [ "$(stat -c %a "${lib}/agent_push.py")" = 444 ]
  [ "$(stat -c %a "${lib}/agent_push_token.py")" = 444 ]
}

@test "a second run replaces rl-agent-gh's modules and leaves their folder read-only" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local lib="${BATS_TEST_TMPDIR}/.local/lib/rl-agent-gh"
  cmp -s "${SCRIPTS_DIR}/../../tools/agent_push.py" "${lib}/agent_push.py"
  [ "$(stat -c %a "${lib}")" = 555 ]
}

@test "rl-agent-gh's modules go under the home folder in the password database, not HOME" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  export PW_HOME="${BATS_TEST_TMPDIR}/pw-home"
  mkdir -p "${PW_HOME}"
  run_isolated "${SETUP}"
  local lib="${PW_HOME}/.local/lib/rl-agent-gh"
  if [[ -d "${lib}" ]]; then
    chmod u+w "${lib}"
  fi
  [ "${status}" -eq 0 ]
  cmp -s "${SCRIPTS_DIR}/../../tools/agent_push.py" "${lib}/agent_push.py"
  [ ! -e "${BATS_TEST_TMPDIR}/.local/lib/rl-agent-gh" ]
}

@test "the run stops when the password database names no home folder" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script getent 'exit 2'
  run_isolated "${SETUP}"
  [ "${status}" -eq 77 ]
  [[ "${output}" == *"no home folder"* ]]
}

@test "each reminder has a service and a timer, every timer persistent and in New York time" {
  local timer
  for timer in "${SCRIPTS_DIR}"/reminders/rl-reminder-*.timer; do
    [ -f "${timer%.timer}.service" ]
    grep -qx 'Persistent=true' "${timer}"
    grep -q '^OnCalendar=.* America/New_York$' "${timer}"
    grep -q '^ExecStart=/usr/bin/notify-send ' "${timer%.timer}.service"
  done
}

@test "without a systemd user manager the idle timer is written but not enabled" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl '[[ "$1 $2" == "--user show-environment" ]] && exit 1
exit 0'
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [ -f "${BATS_TEST_TMPDIR}/.config/systemd/user/rl-timew-idle.timer" ]
  [[ "${output}" == *"rl-timew-idle.timer is written but not enabled"* ]]
}

@test "ClamAV scans Downloads on access and the home folder weekly" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl "printf '%s\\n' \"\$*\" >>'${BATS_TEST_TMPDIR}/systemctl.log'"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local onacc="${BATS_TEST_TMPDIR}/tee/etc/clamav/rl-clamonacc.conf"
  grep -qx 'LocalSocket /var/run/clamav/clamd.ctl' "${onacc}"
  grep -qx "OnAccessIncludePath ${BATS_TEST_TMPDIR}/Downloads" "${onacc}"
  grep -qx 'OnAccessExcludeUname clamav' "${onacc}"
  grep -qx 'OnAccessPrevention yes' "${onacc}"
  grep -qx 'ExecStart=' "${BATS_TEST_TMPDIR}/tee/etc/systemd/system/clamav-clamonacc.service.d/russetleaf.conf"
  grep -q '^ExecStart=/usr/sbin/clamonacc -F --fdpass --config-file=/etc/clamav/rl-clamonacc.conf ' \
    "${BATS_TEST_TMPDIR}/tee/etc/systemd/system/clamav-clamonacc.service.d/russetleaf.conf"
  grep -q '^ExecStart=/usr/bin/clamdscan --multiscan --fdpass --infected ' "${BATS_TEST_TMPDIR}/.config/systemd/user/rl-clamav-weekly.service"
  grep -qx 'OnCalendar=Mon \*-\*-\* 12:00:00 America/New_York' "${BATS_TEST_TMPDIR}/.config/systemd/user/rl-clamav-weekly.timer"
  grep -qx -- '--user enable --now rl-clamav-weekly.timer' "${BATS_TEST_TMPDIR}/systemctl.log"
  [ -d "${BATS_TEST_TMPDIR}/Downloads" ]
  # freshclam starts first; clamd and clamonacc only once the signatures are there
  if [[ -d /run/systemd/system ]]; then
    [ "$(grep -n 'systemctl enable --now clamav-freshclam.service$' "${BATS_TEST_TMPDIR}/sudo.log" | cut -d: -f1)" -lt \
      "$(grep -n 'systemctl enable --now clamav-daemon.socket clamav-daemon.service$' "${BATS_TEST_TMPDIR}/sudo.log" | cut -d: -f1)" ]
    grep -qx 'systemctl restart clamav-clamonacc.service' "${BATS_TEST_TMPDIR}/sudo.log"
  fi
}

@test "without ClamAV's signatures in time the run exits 75 and starts no scanner" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  [[ -d /run/systemd/system ]] || skip "the wait runs only with systemd"
  stub_full_run
  rm "${RL_CLAMAV_DB_DIR}/daily.cld"
  RL_CLAMAV_DB_WAIT=0 run_isolated "${SETUP}"
  [ "${status}" -eq 75 ]
  [[ "${output}" == *"no ClamAV signatures in ${RL_CLAMAV_DB_DIR}"*"journalctl -u clamav-freshclam"* ]]
  run grep -q 'clamav-daemon.service' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "a clamd.conf without a local socket exits 70 and says how to fix it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  printf '%s\n' 'TCPSocket 3310' >"${RL_CLAMD_CONF}"
  run_isolated "${SETUP}"
  [ "${status}" -eq 70 ]
  [[ "${output}" == *"names no LocalSocket"*"dpkg-reconfigure clamav-daemon"* ]]
}

@test "the firewall blocks incoming connections and is turned on" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx 'ufw default deny incoming' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'ufw default allow outgoing' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'ufw --force enable' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "netplan files others can read are set to mode 600, and the others are left alone" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  ln -s "$(command -v find)" "${BIN}/find"
  install -m 644 /dev/null "${RL_NETPLAN_DIR}/01-network-manager-all.yaml"
  install -m 600 /dev/null "${RL_NETPLAN_DIR}/90-NM-test.yaml"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx "chmod 600 ${RL_NETPLAN_DIR}/01-network-manager-all.yaml" "${BATS_TEST_TMPDIR}/sudo.log"
  run ! grep -q '90-NM-test.yaml' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "without CUPS the print spool step changes nothing" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"CUPS is not installed: nothing to change"* ]]
  run ! grep -q 'cupsd.conf' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "CUPS keeps no copies of printed documents, and a second run leaves cupsd.conf alone" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl '[[ "$1 $2 $3" == "is-active --quiet cups" ]]'
  printf '%s\n' 'LogLevel warn' 'PreserveJobFiles 1d' >"${RL_CUPSD_CONF}"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qF "sed -i -e /^[[:space:]]*PreserveJobFiles[[:space:]]/d -e /^# RussetLeaf: no copies of printed documents/d ${RL_CUPSD_CONF}" \
    "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx "tee -a ${RL_CUPSD_CONF}" "${BATS_TEST_TMPDIR}/sudo.log"
  [ "$(cat "${BATS_TEST_TMPDIR}/tee${RL_CUPSD_CONF}")" == $'# RussetLeaf: no copies of printed documents (setup-ubuntu.sh)\nPreserveJobFiles No' ]
  grep -qx 'systemctl restart cups' "${BATS_TEST_TMPDIR}/sudo.log"
  # A cupsd.conf that already has the setting is left alone
  printf '%s\n' 'PreserveJobFiles No' >"${RL_CUPSD_CONF}"
  rm "${BATS_TEST_TMPDIR}/sudo.log"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Already set"* ]]
  run ! grep -q 'cupsd.conf\|restart cups' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "the screen lock is set for every user and locked" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  local tee="${BATS_TEST_TMPDIR}/tee${RL_DCONF_DIR}"
  [ "$(cat "${tee}/profile/user")" == $'user-db:user\nsystem-db:local' ]
  grep -qx 'idle-delay=uint32 3600' "${tee}/db/local.d/00-russetleaf-screen-lock"
  grep -qx 'lock-enabled=true' "${tee}/db/local.d/00-russetleaf-screen-lock"
  grep -qx 'lock-delay=uint32 0' "${tee}/db/local.d/00-russetleaf-screen-lock"
  [ "$(cat "${tee}/db/local.d/locks/00-russetleaf-screen-lock")" == $'/org/gnome/desktop/session/idle-delay\n/org/gnome/desktop/screensaver/lock-enabled\n/org/gnome/desktop/screensaver/lock-delay' ]
  grep -qx 'dconf update' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "the workstation never suspends on idle on AC power, set for the user without sudo" {
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx "set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-timeout 0" "${BATS_TEST_TMPDIR}/gsettings.log"
  grep -qx "set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing'" "${BATS_TEST_TMPDIR}/gsettings.log"
  run ! grep -q gsettings "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "without GNOME's power schema the power step warns and sets nothing" {
  stub_full_run
  NO_POWER_SCHEMA=1 run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"org.gnome.settings-daemon.plugins.power) are not installed: skipped"* ]]
  run ! grep -q '^set ' "${BATS_TEST_TMPDIR}/gsettings.log"
}

@test "an existing dconf user profile gets the system database added, once" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  mkdir -p "${RL_DCONF_DIR}/profile"
  printf 'user-db:user\n' >"${RL_DCONF_DIR}/profile/user"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx "tee -a ${RL_DCONF_DIR}/profile/user" "${BATS_TEST_TMPDIR}/sudo.log"
  [ "$(cat "${BATS_TEST_TMPDIR}/tee${RL_DCONF_DIR}/profile/user")" == 'system-db:local' ]
  # A profile that already reads the system database is left alone
  printf 'system-db:local\n' >>"${RL_DCONF_DIR}/profile/user"
  rm "${BATS_TEST_TMPDIR}/sudo.log"
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  run grep -q "profile/user" "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "the Bitwarden desktop app is installed from the snap store and connected" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx 'snap install bitwarden' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'snap connect bitwarden:password-manager-service' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "an installed Bitwarden snap is not installed again, but is still connected" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  BW_SNAP=1 run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Already installed (the snap updates itself)"* ]]
  run grep -q 'snap install' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
  grep -qx 'snap connect bitwarden:password-manager-service' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "without a running snapd the Bitwarden desktop app is skipped" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  stub_script systemctl '[[ "$*" != *snapd.socket* ]]'
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"snapd is not running: skipped"* ]]
  run grep -q 'snap ' "${BATS_TEST_TMPDIR}/sudo.log"
  [ "${status}" -ne 0 ]
}

@test "--help shows the options and exit codes, and exits 0" {
  run "${SETUP}" --help
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"Usage: setup-ubuntu.sh"* ]]
  [[ "${output}" == *"--no-color"* ]]
  [[ "${output}" != *"localstack"* ]]
  [[ "${output}" == *"64   Invalid option"* ]]
  [[ "${output}" == *"65   A repository key does not have its expected fingerprint"* ]]
  [[ "${output}" == *"72   The apparmor-profiles package has no bwrap-userns-restrict profile"* ]]
  [[ "${output}" == *"78   The Docker snap or a conflicting package is installed"* ]]
}

@test "bubblewrap and Ubuntu's AppArmor profile for it are installed, and the profile loaded" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -E -q '^DEBIAN_FRONTEND=noninteractive apt-get install .* bubblewrap apparmor-profiles apparmor-utils( |$)' "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx "install -m 0644 ${BATS_TEST_TMPDIR}/bwrap-userns-restrict /etc/apparmor.d/bwrap-userns-restrict" "${BATS_TEST_TMPDIR}/sudo.log"
  grep -qx 'apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict' "${BATS_TEST_TMPDIR}/sudo.log"
  # the profile is loaded after the packages that hold it are installed
  [ "$(grep -n 'apparmor-profiles' "${BATS_TEST_TMPDIR}/sudo.log" | head -n 1 | cut -d: -f1)" -lt "$(grep -n 'apparmor_parser' "${BATS_TEST_TMPDIR}/sudo.log" | cut -d: -f1)" ]
  # the restriction itself is never turned off
  run ! grep -q 'apparmor_restrict_unprivileged_userns' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "xdg-dbus-proxy is not installed, since rl-cross-review's confinement has no session bus" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -E -q '^DEBIAN_FRONTEND=noninteractive apt-get install .* bubblewrap( |$)' "${BATS_TEST_TMPDIR}/sudo.log"
  run ! grep -q 'xdg-dbus-proxy' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "without AppArmor running the bubblewrap profile is installed but not loaded" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  RL_APPARMOR_FS="${BATS_TEST_TMPDIR}/no-apparmor" run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  [[ "${output}" == *"AppArmor is not running"* ]]
  grep -qx "install -m 0644 ${BATS_TEST_TMPDIR}/bwrap-userns-restrict /etc/apparmor.d/bwrap-userns-restrict" "${BATS_TEST_TMPDIR}/sudo.log"
  run ! grep -q 'apparmor_parser' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "without the bwrap-userns-restrict profile the run exits 72 and loads nothing" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  RL_BWRAP_PROFILE_SOURCE="${BATS_TEST_TMPDIR}/none" run_isolated "${SETUP}"
  [ "${status}" -eq 72 ]
  [[ "${output}" == *"apparmor-profiles package should install it"* ]]
  run ! grep -q -e '/etc/apparmor.d' -e 'apparmor_parser' "${BATS_TEST_TMPDIR}/sudo.log"
}

@test "cosign is installed globally with mise at its pinned version" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  stub_full_run
  run_isolated "${SETUP}"
  [ "${status}" -eq 0 ]
  grep -qx 'use --global aqua:sigstore/cosign@3.1.7' "${BATS_TEST_TMPDIR}/mise.log"
}

@test "an unknown option exits 64" {
  run "${SETUP}" --bogus
  [ "${status}" -eq 64 ]
  [[ "${output}" == *"invalid option: --bogus"* ]]
}

@test "running as root exits 77 before changing anything" {
  sudo -n true 2>/dev/null || skip "needs passwordless sudo (as in CI)"
  run sudo -n "${SETUP}"
  [ "${status}" -eq 77 ]
  [[ "${output}" == *"not root"* ]]
}

@test "a system other than Ubuntu 24.04 exits 69" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  make_isolated_bin
  fake_os_release debian 12
  run_isolated "${SETUP}"
  [ "${status}" -eq 69 ]
  [[ "${output}" == *"for Ubuntu 24.04 (found debian 12)"* ]]
}

@test "another Ubuntu version exits 69" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  make_isolated_bin
  fake_os_release ubuntu 22.04
  run_isolated "${SETUP}"
  [ "${status}" -eq 69 ]
}

@test "the Docker snap exits 78 and says how to remove it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  make_isolated_bin
  fake_os_release ubuntu 24.04
  stub_script snap '[[ "$1 $2" == "list docker" ]]'
  run_isolated "${SETUP}"
  [ "${status}" -eq 78 ]
  [[ "${output}" == *"sudo snap remove docker"* ]]
}

@test "a package that conflicts with Docker exits 78 and names it" {
  [ "${EUID}" -ne 0 ] || skip "run the tests as a normal user"
  make_isolated_bin
  fake_os_release ubuntu 24.04
  # dpkg-query reports only runc as installed
  stub_script dpkg-query '[[ "${@: -1}" == "runc" ]] && printf "install ok installed"; exit 0'
  run_isolated "${SETUP}"
  [ "${status}" -eq 78 ]
  [[ "${output}" == *"sudo apt-get remove runc"* ]]
}
