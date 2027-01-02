# This program is licensed under the terms of the GNU General Public License v3.0.
"""A bubblewrap confinement that sees only one folder (decisions 11 and 13, both answered A).

The `codex` adapter runs `codex exec` inside it, with an empty temporary folder as the folder
(decision 13, answered A on 2027-01-01). The Kiro adapter, built only if a Kiro month is chosen
(a draft existed at commit 782f5737), would run `kiro-cli` inside it with the clone as the
folder (decision 11, answered A).

The confinement: every namespace but the network's unshared; `/usr` and `/etc` read-only for
the system's programs, libraries, name resolution and certificates, with the folder that
`/etc/resolv.conf` links to under `/run` (systemd-resolved's stub file on Ubuntu) read-only
too, so names resolve; a tmpfs over `/home` with a new empty home directory; a tmpfs `/tmp`;
the folder mounted read-only as the working folder; extra paths (a binary, a schema, the Codex
home) mounted read-only; nothing mounted writable, no other part of the operator's home, and no
session bus socket (the `codex` adapter's decision 23, answered A). The caller passes the child's environment to bubblewrap itself, so a
key is never on bubblewrap's command line, where `/proc` would show it.

On Ubuntu with kernel.apparmor_restrict_unprivileged_userns = 1, bubblewrap needs the AppArmor
profile `bwrap-userns-restrict` to start user namespaces (decision 18, answered A; loaded by
scripts/workstation/setup-ubuntu.sh); tools/tests/test_rl_cross_review_adapters.py skips the real run
where it cannot start, and fails instead when RL_CROSS_REVIEW_REQUIRE_BWRAP=1.
"""
import os
from pathlib import Path

SANDBOX_HOME = '/home/rl-cross-review'
WORKDIR = '/work'
RESOLV_CONF = Path('/etc/resolv.conf')


def system_mounts():
    """Return bubblewrap arguments for the read-only system: /usr, /etc, and the top-level
    folders merged into /usr (symbolic links on a merged-/usr system, bound otherwise)."""
    args = ['--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc']
    for name in ('bin', 'lib', 'lib64', 'sbin'):
        top = Path('/') / name
        if top.is_symlink():
            args += ['--symlink', os.readlink(top), str(top)]
        elif top.is_dir():
            args += ['--ro-bind', str(top), str(top)]
    return args


def resolver_mounts(resolv_conf=RESOLV_CONF):
    """Return bubblewrap arguments that mount, read-only, the folder under /run that
    /etc/resolv.conf links to, or none when it is a plain file or links elsewhere; never /run
    itself, which holds the user's and the system's sockets."""
    if not resolv_conf.is_symlink():
        return []
    folder = resolv_conf.resolve().parent
    run = Path('/run')
    if folder == run or not folder.is_relative_to(run) or not folder.is_dir():
        return []
    return ['--ro-bind', str(folder), str(folder)]


def confinement(folder, inner, binds=(), bwrap='bwrap'):
    """Return the bubblewrap command that runs `inner` with only `folder` visible.

    `binds` are extra (source, target) paths mounted read-only, such as a program's binary."""
    args = [bwrap, '--unshare-all', '--share-net', '--die-with-parent', '--new-session',
            *system_mounts(), *resolver_mounts(), '--proc', '/proc', '--dev', '/dev',
            '--tmpfs', '/tmp', '--tmpfs', '/home', '--dir', SANDBOX_HOME,
            '--setenv', 'HOME', SANDBOX_HOME,
            '--ro-bind', str(Path(folder).resolve()), WORKDIR, '--chdir', WORKDIR]
    for source, target in binds:
        args += ['--ro-bind', str(source), str(target)]
    return args + ['--', *inner]
