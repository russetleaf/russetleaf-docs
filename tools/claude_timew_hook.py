#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code hook (UserPromptSubmit): tell Claude what Timewarrior is tracking.

Runs before each message the operator sends, and adds one line to Claude's context:
the plan step Timewarrior is tracking and since when, or that nothing is being tracked,
so Claude can remind the operator to start or switch the timer (the time tracking in the
Phase 1 plan's "Track the work on GitHub"; decision log, 2026-12-01). Timewarrior never
reads from the terminal here, so the hook cannot wait on its first-run question, and the
hook always exits 0: a problem with Timewarrior never blocks a message.

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_timew_hook.py"
"""
import json
import shutil
import subprocess


def timew(*args):
    """Run a timew command with no terminal input; return its output, or None if it failed."""
    try:
        res = subprocess.run(['timew', *args], stdin=subprocess.DEVNULL, capture_output=True,
                             text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def status():
    if not shutil.which('timew'):
        return ('Timewarrior: not installed (scripts/workstation/setup-ubuntu.sh installs it). '
                'Remind the operator in one line at the start of the reply.')
    active = timew('get', 'dom.active')
    if active is None:
        return ('Timewarrior: no database yet. Remind the operator in one line to run '
                '`timew start <step>` for the plan step being worked on.')
    if active == '1':
        tag = timew('get', 'dom.active.tag.1') or 'untagged'
        start = timew('get', 'dom.active.start') or 'an unknown time'
        return (f"Timewarrior: tracking '{tag}' since {start} (New York time). If the work is on another plan "
                'step, or the tag is not a step number or `pm`, say so in one line.')
    return ('Timewarrior: nothing is being tracked. Start the reply with a one-line reminder to run '
            '`timew start <step>` for the plan step being worked on, or offer to run it.')


def main():
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                             'additionalContext': status()}}))


if __name__ == '__main__':
    main()
