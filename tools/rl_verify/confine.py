# This program is licensed under the terms of the GNU General Public License v3.0.
"""A bubblewrap confinement that sees only the clone (decision 11's design, answered A).

No adapter uses it yet: the Kiro adapter is built only if a Kiro month is chosen (a draft
existed at commit 782f5737), and putting `codex exec` inside it is option A of the spec's
pending brief on how far Codex's reads may reach. It is kept, with its test, so either can use
a confinement already shown to work.

The confinement: every namespace but the network's unshared; `/usr` and `/etc` read-only for
the system's programs, libraries, name resolution and certificates; a tmpfs over `/home` with a
new empty home directory; a tmpfs `/tmp`; the clone mounted read-only as the working folder;
extra files (a binary) mounted read-only; nothing mounted writable and no other part of the
operator's home. The caller passes the child's environment to bubblewrap itself, so a key is
never on bubblewrap's command line, where `/proc` would show it.

On Ubuntu with kernel.apparmor_restrict_unprivileged_userns = 1, bubblewrap needs the AppArmor
profile `bwrap-userns-restrict` to start user namespaces; tools/tests/test_rl_verify_adapters.py
skips the real run where it cannot start, and fails instead when RL_VERIFY_REQUIRE_BWRAP=1.
"""
import os
from pathlib import Path

SANDBOX_HOME = '/home/rl-verify'
WORKDIR = '/work'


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


def confinement(clone, inner, binds=()):
    """Return the bubblewrap command that runs `inner` with only the clone visible.

    `binds` are extra (source, target) files mounted read-only, such as a program's binary."""
    args = ['bwrap', '--unshare-all', '--share-net', '--die-with-parent', '--new-session',
            *system_mounts(), '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
            '--tmpfs', '/home', '--dir', SANDBOX_HOME, '--setenv', 'HOME', SANDBOX_HOME,
            '--ro-bind', str(Path(clone).resolve()), WORKDIR, '--chdir', WORKDIR]
    for source, target in binds:
        args += ['--ro-bind', str(source), str(target)]
    return args + ['--', *inner]
