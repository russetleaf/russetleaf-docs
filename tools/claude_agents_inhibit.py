#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code hook: keep the workstation awake while Claude Code runs.

Background agents keep working while the operator is away, and a suspended workstation
stops them. The setup script, scripts/workstation/setup-ubuntu.sh, turns off the GNOME
automatic suspend on AC power; on top of that, at each session start (SessionStart: a new session, a resume, a `/clear` or
a compaction), this hook starts or refreshes a transient systemd user unit,
`rl-agents-inhibit.service`, that holds a logind inhibitor lock:

  systemd-inhibit --what=sleep:idle --who=russetleaf-agents
                  --why="Background agents running" --mode=block sleep 12h

`sleep` blocks suspend and hibernation, and `idle` blocks the automatic suspend that
follows idle time; neither stops the screen lock. The lock ends after 12 hours, or when
the unit is stopped (`systemctl --user stop rl-agents-inhibit.service`), so a session
that ends without a goodbye never leaves the machine awake for good; each later
SessionStart restarts the 12 hours. The unit is shared by every session on the
workstation. No sudo: systemd's polkit policy allows an active or inactive local
session's user to take both locks without authentication (decision log, 2026-12-29).

Check it with `systemd-inhibit --list`, which shows `russetleaf-agents`. The hook never
blocks Claude Code: it always exits 0, prints nothing on success, and prints one warning
to stderr when the lock cannot be taken (no systemd user manager, for example).

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_agents_inhibit.py"
"""
import shutil
import subprocess
import sys

UNIT = 'rl-agents-inhibit.service'
WHO = 'russetleaf-agents'
WHY = 'Background agents running'
DURATION = '12h'
TIMEOUT_SECONDS = 10


def inhibit_command():
    """The systemd-run command that starts the unit holding the lock."""
    return [
        'systemd-run', '--user', '--quiet', '--collect',
        f'--unit={UNIT}',
        f'--description=RussetLeaf: keep the workstation awake while agents run ({DURATION})',
        'systemd-inhibit', '--what=sleep:idle', f'--who={WHO}', f'--why={WHY}',
        '--mode=block', '--no-ask-password', 'sleep', DURATION,
    ]


def run(args):
    """Run a command quietly; return its exit code, or None when it cannot run."""
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=TIMEOUT_SECONDS, check=False).returncode
    except (OSError, subprocess.TimeoutExpired):
        return None


def refresh():
    """Stop any running unit, then start a new one. Return a warning, or None."""
    if shutil.which('systemd-run') is None or shutil.which('systemctl') is None:
        return 'systemd-run or systemctl not found'
    # Stopping a unit that is not loaded fails harmlessly; reset-failed clears a unit
    # left failed, whose name would make systemd-run refuse.
    run(['systemctl', '--user', 'stop', UNIT])
    run(['systemctl', '--user', 'reset-failed', UNIT])
    code = run(inhibit_command())
    if code != 0:
        return f'systemd-run exited {code}'
    return None


def main():
    # The SessionStart payload on stdin is not needed; read it so the writer never blocks.
    try:
        sys.stdin.read()
    except (OSError, ValueError):
        pass
    warning = refresh()
    if warning:
        print(f'claude_agents_inhibit: the sleep inhibitor lock was not taken ({warning}); '
              'the workstation may suspend while agents run', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
