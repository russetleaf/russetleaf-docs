#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code status line and hook: record the subscription's usage so the coding agent can act on it.

Claude Code gives the status line command the session's rate limits on standard input
(`rate_limits.five_hour.used_percentage` and `.resets_at`, in Unix seconds, and the same for
`seven_day`; https://code.claude.com/docs/en/statusline.md), for claude.ai subscribers and only
after the session's first response. Nothing else that a script can read gives them without a
credential, and asking Claude for them would itself spend usage.

Two modes:

  statusline  Reads the status line's JSON, saves the rate limits to
              ~/.local/state/russetleaf/usage.json, and prints one line for the status bar:
              the five-hour use, its reset time in New York time, the seven-day use, the
              pacing segment ("Pace 5h U53%/T78% ▼ · 7d U27%/T70% ▼": each window's usage U,
              its elapsed share T, and an arrow against the target, T x 0.85: ▼ behind by
              more than 5 points, ▲ ahead by more than 5, = on pace) and the threshold at which the agent stops its
              background agents.
  prompt      (UserPromptSubmit hook) Adds one line to Claude's context with the saved figures,
              how old they are, and the threshold, which applies to each window reported (a
              plan with only a weekly limit reports only the seven-day window), so the agent
              stops its agents at the threshold and schedules their restart for one minute after the reset (AGENTS.md,
              "Work resumes by itself after a usage limit").

The Stop hook, tools/claude_open_items_hook.py, imports threshold(), due_stop() and
pace_windows() from here, so the stop is enforced after every turn, agent-only turns included,
and the pacing check uses the same targets as the status bar.

The threshold is 90 (per cent) unless ~/.local/state/russetleaf/usage-threshold holds another
whole number from 1 to 100; the operator changes it in the session ("agents threshold 70"), and
the agent writes the file. Both modes always exit 0: a problem here never blocks the status line
or a message.

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" statusline
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" prompt
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

STATE_DIR = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'
USAGE_FILE = STATE_DIR / 'usage.json'
THRESHOLD_FILE = STATE_DIR / 'usage-threshold'
DEFAULT_THRESHOLD = 90
NEW_YORK = ZoneInfo('America/New_York')
# Figures older than this never stop the agents: the status line stopped reporting them.
STALE_AFTER = 6 * 3600
# Each window: the record's key prefix, its name in messages, and its length in seconds.
WINDOWS = (('five_hour', 'five-hour', 5 * 3600), ('seven_day', 'seven-day', 7 * 86400))
# Pacing: usage aims at about 85% of each window by its reset; a window more than 5 points from
# its target is behind or ahead (decision log, 2026-12-29).
PACE_AIM, PACE_SLACK = 0.85, 5.0


def threshold():
    """Return the stop threshold in per cent: the file's whole number from 1 to 100, else 90."""
    try:
        value = int(THRESHOLD_FILE.read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        return DEFAULT_THRESHOLD
    return value if 1 <= value <= 100 else DEFAULT_THRESHOLD


def window(limits, name):
    """Return (used per cent, resets_at seconds) for one window, or (None, None) when absent."""
    data = limits.get(name) if isinstance(limits, dict) else None
    if not isinstance(data, dict):
        return None, None
    pct, reset = data.get('used_percentage'), data.get('resets_at')
    pct = float(pct) if isinstance(pct, (int, float)) else None
    reset = int(reset) if isinstance(reset, (int, float)) else None
    return pct, reset


def windows_over(record, limit):
    """[(name, used per cent, resets_at, length in seconds)] for each window at or above the threshold."""
    over = []
    for key, name, length in WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if isinstance(pct, (int, float)) and pct >= limit:
            over.append((name, pct, reset if isinstance(reset, (int, float)) else None, length))
    return over


def due_stop(record, limit, now):
    """[(name, resets_at, window start)] for each window that calls for the stop now.

    Empty when there is no record, when it has no saved_at or is older than STALE_AFTER, and
    for a window whose reset time has passed, so old or missing figures never stop the agents.
    resets_at is None when the window gave no reset; the window then starts its length before now."""
    if not isinstance(record, dict):
        return []
    saved = record.get('saved_at')
    if not isinstance(saved, (int, float)) or now - saved > STALE_AFTER:
        return []
    due = []
    for name, _, reset, length in windows_over(record, limit):
        if reset is not None and reset <= now:
            continue
        due.append((name, reset, (reset if reset is not None else now) - length))
    return due


def ny_time(seconds, with_date=False):
    """Format Unix seconds as New York time (HH:MM, or YYYY-MM-DD HH:MM)."""
    fmt = '%Y-%m-%d %H:%M' if with_date else '%H:%M'
    return datetime.fromtimestamp(seconds, NEW_YORK).strftime(fmt)


def save(payload, now):
    """Save the rate limits from the status line's JSON; return the saved record, or None."""
    five_pct, five_reset = window(payload.get('rate_limits'), 'five_hour')
    seven_pct, seven_reset = window(payload.get('rate_limits'), 'seven_day')
    if five_pct is None and seven_pct is None:
        return None
    record = {
        'five_hour_used_percentage': five_pct,
        'five_hour_resets_at': five_reset,
        'seven_day_used_percentage': seven_pct,
        'seven_day_resets_at': seven_reset,
        'saved_at': int(now),
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = USAGE_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(record) + '\n', encoding='utf-8')
    tmp.replace(USAGE_FILE)
    return record


def load():
    """Return the saved record, or None."""
    try:
        return json.loads(USAGE_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def pace_windows(record, now):
    """[(name, used per cent, elapsed per cent, target per cent)] for each window with a usage
    figure and a reset still to come. Elapsed is 1 - (reset - now) / length, kept within 0 to
    1; the target is elapsed x 0.85 x 100 (AGENTS.md, "Background work is paced to the usage
    windows"; decision log, 2026-12-29)."""
    paces = []
    if not isinstance(record, dict):
        return paces
    for key, name, length in WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if not isinstance(pct, (int, float)) or not isinstance(reset, (int, float)) or reset <= now:
            continue
        elapsed = min(1.0, max(0.0, 1 - (reset - now) / length))
        paces.append((name, float(pct), elapsed * 100, elapsed * PACE_AIM * 100))
    return paces


def pace_arrow(used, target):
    """▼ behind (used below target - 5), ▲ ahead (above target + 5), = on pace."""
    if used < target - PACE_SLACK:
        return '▼'
    if used > target + PACE_SLACK:
        return '▲'
    return '='


def pace_segment(record, now):
    """The status bar's pacing segment, such as "Pace 5h U53%/T78% ▼ · 7d U27%/T70% ▼", or ''.
    T is the elapsed share of the window; the arrow compares usage with the target, 85% of T
    (decision log, 2026-12-29, "status T: time")."""
    short = {'five-hour': '5h', 'seven-day': '7d'}
    parts = [f'{short.get(name, name)} U{used:.0f}%/T{elapsed:.0f}% {pace_arrow(used, target)}'
             for name, used, elapsed, target in pace_windows(record, now)]
    return 'Pace ' + ' · '.join(parts) if parts else ''


def status_line(record, limit, now=None):
    """Return the status bar's line; with now, it includes the pacing segment."""
    if not record:
        return f'usage: not yet reported · stop agents at {limit}%'
    parts = []
    pct, reset = record.get('five_hour_used_percentage'), record.get('five_hour_resets_at')
    if pct is not None:
        parts.append(f'5h {pct:.0f}%' + (f' (resets {ny_time(reset)})' if reset else ''))
    pct, reset = record.get('seven_day_used_percentage'), record.get('seven_day_resets_at')
    if pct is not None:
        parts.append(f'7d {pct:.0f}%' + (f' (resets {ny_time(reset, with_date=True)})' if reset else ''))
    segment = pace_segment(record, now) if now is not None else ''
    if segment:
        parts.append(segment)
    parts.append(f'stop agents at {limit}%')
    return ' · '.join(parts)


def prompt_context(record, limit, now):
    """Return the line added to Claude's context before each message."""
    if not record:
        return ('Usage: no figures saved yet (the status line saves them after the session\'s first '
                f'response). Threshold {limit}%.')
    age = int((now - record.get('saved_at', now)) // 60)
    parts = []
    for key, name, _ in WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if pct is None:
            parts.append(f'{name} not reported')
            continue
        text = f'{name} {pct:.0f}%'
        if reset:
            text += f', resets {ny_time(reset, with_date=True)} New York'
        parts.append(text)
    over = [(name, reset) for name, _, reset, _ in windows_over(record, limit)]
    line = 'Usage: ' + '; '.join(parts) + f'; saved {age} min ago; threshold {limit}% (applies to each window).'
    if over:
        resets = [reset for _, reset in over if reset]
        restart = (f' one minute after {ny_time(max(resets), with_date=True)} New York, the later reset of the '
                   'windows at or above it' if resets else ' once the window resets')
        line += (f' AT OR ABOVE THE THRESHOLD ({", ".join(name for name, _ in over)}): stop every background '
                 f'agent now (each commits and pushes), push the resume point, and schedule the restart{restart}.')
    return line


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    now = time.time()
    try:
        if mode == 'statusline':
            try:
                payload = json.load(sys.stdin)
            except ValueError:
                payload = {}
            record = save(payload if isinstance(payload, dict) else {}, now) or load()
            print(status_line(record, threshold(), now))
        elif mode == 'prompt':
            print(json.dumps({'hookSpecificOutput': {
                'hookEventName': 'UserPromptSubmit',
                'additionalContext': prompt_context(load(), threshold(), now)}}))
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
