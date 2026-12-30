#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code status line and hook: record the subscription's usage so the coding agent can act on it.

Claude Code gives the status line command the session's rate limits on standard input
(`rate_limits.five_hour.used_percentage` and `.resets_at`, in Unix seconds, and the same for
`seven_day`; https://code.claude.com/docs/en/statusline.md), for claude.ai subscribers and only
after the session's first response. Nothing else that a script can read gives them without a
credential, and asking Claude for them would itself spend usage, so this script makes no
Claude call and reads no credential: its only input is the status line's JSON.

Two modes:

  statusline  Reads the status line's JSON, saves the rate limits to
              ~/.local/state/russetleaf/usage.json, and prints one line for the status bar:
              the five-hour use, its reset time in New York time, the seven-day use, the
              pacing segment ("Pace 5h U53%/T78% ▼ · 7d U27%/T70% ▼": each window's usage U,
              its elapsed share T, and an arrow against the target, T x 0.95: ▼ behind by
              more than 5 points, ▲ ahead by more than 5, = on pace) and the stop segment
              ("stop: proj 61%/98%", the highest window's use plus ten minutes at its burn
              rate against the 98% line; "stop at 90% (no history)" with no burn rate yet;
              "stop at 70%" with the operator's override). Each
              save also adds a sample to ~/.local/state/russetleaf/usage-history.json, which
              keeps the last hour.
  prompt      (UserPromptSubmit hook) Adds one line to Claude's context with the saved figures,
              how old they are, and the stop rule, which applies to each window reported (a
              plan with only a weekly limit reports only the seven-day window), so the agent
              stops its agents when it is due and schedules their restart for one minute after the reset
              (CLAUDE.md, "Work stops before a usage limit and resumes by itself").

The stop is projected (decision log, 2026-12-29): a window calls for it when its used share plus
ten minutes at the last fifteen minutes' burn rate (burn_rate()) would reach 98 per cent before
the reset, ten minutes being the time agents need to commit, push and save the resume point; with
no burn-rate history, at 90 per cent. A burn rate needs at least three samples spanning at least
five minutes (MIN_SAMPLES, MIN_SPAN) in the last fifteen; with fewer, the 90 per cent fallback
applies, so two samples seconds apart never give a rate. The projected stop is therefore off for
the first five minutes of history (after a session starts or a window resets), when the 90 per
cent fallback covers it. Each sample keeps every window's resets_at, and a fall in usage counts
as a reset only when that window's resets_at moved by more than a minute (RESET_TOLERANCE), so
small shifts in the status line's figure do not cut the history; a sample saved without
resets_at never marks a reset. Otherwise a sample below the running maximum is ignored as a stale figure (on 2026-12-30 a stale
71 then 72 nine seconds later gave 6.67 points a minute and held a false stop for over three
hours). When ~/.local/state/russetleaf/usage-threshold holds a
whole number from 1 to 100 (the operator's "agents threshold 70", written by the agent), that
fixed threshold replaces the projection.

The Stop hook, tools/claude_open_items_hook.py, imports threshold_override(), should_stop(),
load_history() and pace_windows() from here, so the stop is enforced after every turn,
agent-only turns included, and the pacing check uses the same targets as the status bar. Both
modes always exit 0: a problem here never blocks the status line or a message.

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
HISTORY_FILE = STATE_DIR / 'usage-history.json'
DEFAULT_THRESHOLD = 90
# The projected stop (decision log, 2026-12-29): stop when the used share plus STOP_LEAD minutes
# at the burn rate of the last BURN_SPAN seconds would reach PROJECTED_LIMIT before the reset;
# STOP_LEAD is the time agents need to commit, push and save the resume point. With no burn rate,
# DEFAULT_THRESHOLD applies. HISTORY_SPAN is how long samples are kept. A burn rate needs at least
# MIN_SAMPLES samples spanning at least MIN_SPAN seconds after any reset.
PROJECTED_LIMIT, STOP_LEAD, BURN_SPAN, HISTORY_SPAN = 98.0, 10.0, 15 * 60, 3600
# A window's resets_at counts as changed (a reset) only when it moves by more than RESET_TOLERANCE
# seconds, so small shifts in the status line's figure do not cut the history.
MIN_SAMPLES, MIN_SPAN, RESET_TOLERANCE = 3, 5 * 60, 60
NEW_YORK = ZoneInfo('America/New_York')
# Figures older than this never stop the agents: the status line stopped reporting them.
STALE_AFTER = 6 * 3600
# Each window: the record's key prefix, its name in messages, and its length in seconds.
WINDOWS = (('five_hour', 'five-hour', 5 * 3600), ('seven_day', 'seven-day', 7 * 86400))
# Pacing: usage aims at about 95% of each window by its reset; a window more than 5 points from
# its target is behind or ahead (decision log, 2026-12-29).
PACE_AIM, PACE_SLACK = 0.95, 5.0


def threshold_override():
    """Return the operator's fixed threshold ("agents threshold <n>"): the file's whole number
    from 1 to 100, else None, which means the projected stop applies."""
    try:
        value = int(THRESHOLD_FILE.read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        return None
    return value if 1 <= value <= 100 else None


def threshold():
    """Return the fixed stop threshold in per cent: the override, else 90 (the fallback)."""
    override = threshold_override()
    return DEFAULT_THRESHOLD if override is None else override


def window(limits, name):
    """Return (used per cent, resets_at seconds) for one window, or (None, None) when absent."""
    data = limits.get(name) if isinstance(limits, dict) else None
    if not isinstance(data, dict):
        return None, None
    pct, reset = data.get('used_percentage'), data.get('resets_at')
    pct = float(pct) if isinstance(pct, (int, float)) else None
    reset = int(reset) if isinstance(reset, (int, float)) else None
    return pct, reset


def load_history():
    """Return the saved samples, [{'t', 'five_hour', 'seven_day', 'five_hour_resets_at',
    'seven_day_resets_at'}], oldest first, or [] (samples saved before 2026-12-30 have no
    resets_at)."""
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [s for s in data if isinstance(s, dict) and isinstance(s.get('t'), (int, float))] \
        if isinstance(data, list) else []


def record_sample(record, now):
    """Add the record's figures to the history and drop samples older than HISTORY_SPAN."""
    history = [s for s in load_history() if now - s['t'] <= HISTORY_SPAN and s['t'] <= now]
    sample = {'t': int(now)}
    for key, _, _ in WINDOWS:
        sample[key] = record.get(f'{key}_used_percentage')
        sample[f'{key}_resets_at'] = record.get(f'{key}_resets_at')
    history.append(sample)
    tmp = HISTORY_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(history) + '\n', encoding='utf-8')
    tmp.replace(HISTORY_FILE)


def burn_rate(window, now, history=None):
    """Points per minute used in one window ('five_hour' or 'seven_day') over the last BURN_SPAN
    seconds, from the first to the last sample kept in that span.

    Samples before the last reset, a move of more than RESET_TOLERANCE seconds in the window's
    resets_at (a sample without one never marks a reset), are left out; after it, a
    sample below the running maximum is ignored as a stale figure, since usage never falls within
    one window. None when fewer than MIN_SAMPLES samples remain or they span less than MIN_SPAN
    seconds, so the caller's fallback applies."""
    if history is None:
        history = load_history()
    points = []
    for s in history:
        if isinstance(s.get(window), (int, float)) and now - BURN_SPAN <= s['t'] <= now:
            reset = s.get(f'{window}_resets_at')
            points.append((s['t'], float(s[window]), reset if isinstance(reset, (int, float)) else None))
    points.sort(key=lambda p: p[0])
    for i in range(len(points) - 1, 0, -1):
        before, after = points[i - 1][2], points[i][2]
        if before is not None and after is not None and abs(after - before) > RESET_TOLERANCE:
            points = points[i:]
            break
    kept, highest = [], None
    for t, pct, _ in points:
        if highest is None or pct >= highest:
            kept.append((t, pct))
            highest = pct
    if len(kept) < MIN_SAMPLES or kept[-1][0] - kept[0][0] < MIN_SPAN:
        return None
    return (kept[-1][1] - kept[0][1]) / ((kept[-1][0] - kept[0][0]) / 60)


def should_stop(record, history, now, threshold_override=None):
    """[(name, resets_at, window start, basis)] for each window that calls for the stop now.

    With threshold_override, a window stops at or above it. Otherwise it stops when its used share
    plus STOP_LEAD minutes (fewer when the reset is nearer) at its burn rate reaches
    PROJECTED_LIMIT, or, with no burn rate, at DEFAULT_THRESHOLD. Empty for no record, a record
    older than STALE_AFTER, and a window whose reset has passed. basis says why, for messages."""
    if not isinstance(record, dict):
        return []
    saved = record.get('saved_at')
    if not isinstance(saved, (int, float)) or now - saved > STALE_AFTER:
        return []
    due = []
    for key, name, length in WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if not isinstance(pct, (int, float)):
            continue
        reset = reset if isinstance(reset, (int, float)) else None
        if reset is not None and reset <= now:
            continue
        if threshold_override is not None:
            stop = pct >= threshold_override
            basis = f'{pct:.0f}% used, at or above the threshold of {threshold_override}%'
        else:
            rate = burn_rate(key, now, history or [])
            if rate is None:
                stop = pct >= DEFAULT_THRESHOLD
                basis = f'{pct:.0f}% used, at or above {DEFAULT_THRESHOLD}% (no burn-rate history)'
            else:
                projected, lead = projection(pct, reset, rate, now)
                stop = projected >= PROJECTED_LIMIT
                basis = (f'projected {projected:.0f}% within {lead:.0f} min at {rate:.2f} points a minute, '
                         f'at or above {PROJECTED_LIMIT:.0f}%')
        if stop:
            due.append((name, reset, (reset if reset is not None else now) - length, basis))
    return due


def projection(pct, reset, rate, now):
    """(projected per cent, lead in minutes): the used share plus STOP_LEAD minutes, or the
    minutes to the reset when fewer, at the burn rate (a falling rate counts as none)."""
    lead = STOP_LEAD if reset is None else min(STOP_LEAD, (reset - now) / 60)
    return pct + max(rate, 0.0) * lead, lead


def stop_label(override):
    """The stop rule for messages: the override's per cent, else the projected limit."""
    return f'{override}%' if override is not None else f'projected {PROJECTED_LIMIT:.0f}%'


def stop_segment(record, history, now, override):
    """The status bar's stop segment: "stop at <n>%" with the override; otherwise the highest
    window's projection against the line, such as "stop: proj 61%/98%", or "stop at 90% (no
    history)" when no window has a burn rate (or now is not known)."""
    if override is not None:
        return f'stop at {override}%'
    highest = None
    if isinstance(record, dict) and now is not None:
        for key, _, _ in WINDOWS:
            pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
            if not isinstance(pct, (int, float)):
                continue
            reset = reset if isinstance(reset, (int, float)) else None
            if reset is not None and reset <= now:
                continue
            rate = burn_rate(key, now, history or [])
            if rate is None:
                continue
            projected = projection(pct, reset, rate, now)[0]
            highest = projected if highest is None else max(highest, projected)
    if highest is None:
        return f'stop at {DEFAULT_THRESHOLD}% (no history)'
    return f'stop: proj {highest:.0f}%/{PROJECTED_LIMIT:.0f}%'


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
    record_sample(record, now)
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
    1; the target is elapsed x 0.95 x 100 (CLAUDE.md, "Background work is paced to the usage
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
    T is the elapsed share of the window; the arrow compares usage with the target, 95% of T
    (decision log, 2026-12-29, "status T: time")."""
    short = {'five-hour': '5h', 'seven-day': '7d'}
    parts = [f'{short.get(name, name)} U{used:.0f}%/T{elapsed:.0f}% {pace_arrow(used, target)}'
             for name, used, elapsed, target in pace_windows(record, now)]
    return 'Pace ' + ' · '.join(parts) if parts else ''


def status_line(record, limit, now=None, history=None):
    """Return the status bar's line; with now, it includes the pacing segment and the projected
    stop (stop_segment(), from history, or the saved history when None). limit is the override,
    or None for the projected stop."""
    if not record:
        return f'usage: not yet reported · {stop_segment(None, [], now, limit)}'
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
    if limit is None and now is not None and history is None:
        history = load_history()
    parts.append(stop_segment(record, history, now, limit))
    return ' · '.join(parts)


def stop_rule(limit):
    """The prompt line's statement of the stop rule, for the override or None."""
    if limit is not None:
        return f'threshold {limit}% (applies to each window).'
    return (f'stop projected at {PROJECTED_LIMIT:.0f}% ({STOP_LEAD:.0f} minutes at the last 15 minutes\' '
            f'burn rate, {DEFAULT_THRESHOLD}% without burn-rate history; applies to each window).')


def prompt_context(record, limit, now):
    """Return the line added to Claude's context before each message; limit is the override, or
    None for the projected stop."""
    if not record:
        return ('Usage: no figures saved yet (the status line saves them after the session\'s first '
                f'response). Stop at {stop_label(limit)}.')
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
    due = should_stop(dict(record, saved_at=record.get('saved_at', now)), load_history(), now, limit)
    line = 'Usage: ' + '; '.join(parts) + f'; saved {age} min ago; {stop_rule(limit)}'
    if due:
        resets = [reset for _, reset, _, _ in due if reset]
        restart = (f' one minute after {ny_time(max(resets), with_date=True)} New York, the later reset of the '
                   'windows that call for it' if resets else ' once the window resets')
        line += (f' STOP DUE ({", ".join(name for name, _, _, _ in due)}): '
                 f'{"; ".join(basis for _, _, _, basis in due)}. Stop every background '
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
            print(status_line(record, threshold_override(), now))
        elif mode == 'prompt':
            print(json.dumps({'hookSpecificOutput': {
                'hookEventName': 'UserPromptSubmit',
                'additionalContext': prompt_context(load(), threshold_override(), now)}}))
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
