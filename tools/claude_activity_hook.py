#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code hook: record when Claude is working, for the Timewarrior idle job.

The idle job (scripts/workstation/timew-idle.sh) stops Timewarrior after 15 minutes
without keyboard or mouse input. Time Claude spends working while the operator is away
is project work, so this hook tells the idle job when Claude is working: each session
writes one file, `<state>/russetleaf/claude-activity/<session id>`, holding `busy` or
`done` and the time in seconds since the epoch.

- `busy` on each message the operator sends (UserPromptSubmit) and on every tool call,
  before and after it runs (PreToolUse, PostToolUse), so a
  long piece of work keeps the time fresh;
- `done` when Claude finishes its reply and waits for the operator (Stop).

While a session is busy with a time less than 30 minutes old, the idle job keeps the
timer running; otherwise it counts the idle time from the later of the last input and
the last activity of any session. Files more than a day old are removed. The hook never
blocks Claude: it always exits 0 and prints nothing.

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" busy
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" done
"""
import json
import os
import re
import sys
import time
from pathlib import Path

STATE_DIR = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'
ACTIVITY_DIR = STATE_DIR / 'claude-activity'
MAX_AGE_SECONDS = 24 * 60 * 60


def session_id(payload):
    """The hook payload's session ID, reduced to characters safe in a file name."""
    raw = str(payload.get('session_id') or 'unknown')
    return re.sub(r'[^A-Za-z0-9_-]', '_', raw)[:100] or 'unknown'


def remove_old(now):
    """Remove the files of sessions not heard from for a day."""
    for path in ACTIVITY_DIR.iterdir():
        try:
            if now - path.stat().st_mtime > MAX_AGE_SECONDS:
                path.unlink()
        except OSError:
            pass


def record(state, payload, now=None):
    now = int(time.time() if now is None else now)
    ACTIVITY_DIR.mkdir(parents=True, exist_ok=True)
    path = ACTIVITY_DIR / session_id(payload)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(f'{state} {now}\n')
    tmp.replace(path)
    remove_old(now)


def main(argv):
    state = argv[1] if len(argv) > 1 else ''
    if state not in ('busy', 'done'):
        return 0
    try:
        payload = json.loads(sys.stdin.read() or '{}')
    except (ValueError, OSError):
        payload = {}
    try:
        record(state, payload if isinstance(payload, dict) else {})
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
