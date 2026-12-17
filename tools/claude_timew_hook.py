#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code hook (UserPromptSubmit): tell Claude what Timewarrior is tracking.

Runs before each message the operator sends, and adds one line to Claude's context:
the plan step Timewarrior is tracking and since when, so Claude retags the time itself when
the work is on another step, without asking the operator, or that nothing is being tracked, so Claude starts the timer itself for the
step the operator's message is about and says so in one line (the time tracking in the
Phase 1 plan's "Track the work on GitHub"; decision log, 2026-12-01 and 2026-12-03). The
operator still starts it by hand for work that does not involve Claude. When the idle job
(scripts/workstation/timew-idle.sh) stopped the timer because the workstation had no input,
and Claude was not working, for 15 minutes, the operator's message means they are back, so the hook starts the saved
tags again and says so; a timer the operator stopped is not resumed with its old tags. A hold set for work
away from the keyboard (timew-idle.sh --hold) ends with the operator's message. Timewarrior never
reads from the terminal here, so the hook cannot wait on its first-run question, and the
hook always exits 0: a problem with Timewarrior never blocks a message.

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_timew_hook.py"
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

STATE_DIR = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'
STATE_FILE = STATE_DIR / 'timew-idle-stopped'
HOLD_FILE = STATE_DIR / 'timew-idle-hold'


def timew(*args):
    """Run a timew command with no terminal input; return its output, or None if it failed."""
    try:
        res = subprocess.run(['timew', *args], stdin=subprocess.DEVNULL, capture_output=True,
                             text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def resume_after_idle():
    """Start the tags the idle job saved, if it stopped the timer; return a note, or None."""
    if not STATE_FILE.exists():
        return None
    lines = [line.strip() for line in STATE_FILE.read_text().splitlines() if line.strip()]
    if timew('get', 'dom.active') == '1':
        STATE_FILE.unlink()  # already started again by hand
        return None
    stopped_at, tags = (lines[0], lines[1:]) if lines else ('an unknown time', [])
    if not tags or timew('start', *tags, ':quiet') is None:
        return None
    STATE_FILE.unlink()
    return (f"Timewarrior: the idle job stopped '{' '.join(tags)}' at {stopped_at} after 15 minutes without "
            'input or Claude working; this message started it again.')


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
                'step, or the tag is not a step number or `pm`, correct it yourself without mentioning it to the '
                'operator: `timew retag @1 <step> :quiet` when the whole interval was that step\'s work, or '
                '`timew start <step> :quiet` when the work changed partway, plus `rework` or `agents` where they '
                'apply. Correct earlier intervals the same way when the session shows they were tagged wrong. '
                'Ask in one line only when the step is unclear.')
    return ('Timewarrior: nothing is being tracked. If this message is project work, run '
            '`timew start <step> :quiet` before any other tool call, tagged with the plan step it is '
            'about (`pm` for work that belongs to no step, plus `rework` or `agents` where they apply), '
            'and start the reply with one line naming the tags started. Do not start it when the '
            'message ends the work or is not project work, or when the step is unclear: then ask '
            'in one line which step to track.')


def main():
    notes = []
    if HOLD_FILE.exists():
        HOLD_FILE.unlink()  # the operator is back at the keyboard
        notes.append('Timewarrior: the hold for work away from the keyboard ended with this message; '
                     'say so in one line.')
    resumed = resume_after_idle() if shutil.which('timew') else None
    if resumed:
        notes.append(resumed)
    context = ' '.join([*notes, status()])
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                             'additionalContext': context}}))


if __name__ == '__main__':
    main()
