#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code status line and hook: record the subscription's usage so the coding agent can act on it.

Claude Code gives the status line command the session's rate limits on standard input
(`rate_limits.five_hour.used_percentage` and `.resets_at`, in Unix seconds, and the same for
`seven_day`; https://code.claude.com/docs/en/statusline.md), for claude.ai subscribers and only
after the session's first response. Nothing else that a script can read gives them without a
credential, and asking Claude for them would itself spend usage, so this script makes no
Claude call and reads no credential: its inputs are the status line's or hook's JSON and the
operator's presence (tools/claude_presence.py).

Two modes:

  statusline  Reads the status line's JSON, saves the rate limits to
              ~/.local/state/russetleaf/usage.json, adds a sample to usage-history.json (at
              most one a minute, the last 24 hours kept, each with both windows' resets_at),
              and prints one line for the status bar: the five-hour use and reset, the
              seven-day use and reset, the pacing segment ("Pace 7d U27%/L45% ▼ · budget
              4.8%/window · rate 0.25 default · 5h C75% · agents 6-10 · present") and the
              stop segment ("stop 5h 90% · 7d 99.5%", or "stop at 70%" with the operator's
              override). A second line shows the work and the open items (the operator's answer
              to quiet-interface decision 1, B, 2026-12-31; activity_line()): "agents 3 running
              (2 prep, 1 reviewer) · decisions 11 · approvals waiting 1 · next: R46 rating",
              from background-tasks.json (written by tools/claude_tasks_hook.py; its age is
              added when 10 minutes or older), the count of ranked items in open-items.md's
              Decisions section, waiting-runs.json (the Stop hook's last lookup) and the first
              item's title; each part is left out when its file cannot be read, and the line
              when all are. It reads small state files only. .claude/settings.json re-runs the
              status line every 15 seconds (`refreshInterval`), so both lines stay current while
              the session waits on agents.
  prompt      (UserPromptSubmit hook) Adds one line to Claude's context with the saved figures,
              how old they are, the pacing plan and the stop rule, and, when a stop is due,
              the order to stop the agents and when to schedule their restart. Nothing in the
              console's test session, which runs no agents, and only when all three hold
              (console_test_state(), quiet-interface decision 6, B, 2027-01-02):
              RL_CONSOLE_TEST=1 (CONSOLE_TEST_ENV, set by scripts/workstation/rl-console.sh
              --test), the input's session_id equal to the first line of
              ~/.local/state/russetleaf/console-session, and that file's second line "test=1".
              With the variable alone, the line is added as usual, after one line saying the
              variable was ignored; see tools/claude_open_items_hook.py. The Stop hook's
              console detection (console_state()) is kept here beside it, on the same reader:
              RL_CONSOLE=1 (CONSOLE_ENV, set by rl-console.sh in both builds) and the input's
              session_id equal to the first line of console-session.

Even-flow pacing on the weekly limit (brief 293, "Pacing: A" as amended for catch-up, answered
2026-12-30; pace_plan()):

1. **Budget per window:** (100 - seven-day used) / five-hour windows left before the weekly
   reset, recomputed on every call, so lost hours spread over the windows left (10% used with
   2 days left: 90 / 9.6 = 9.4 weekly points a window).
2. **Exchange rate** between the meters, in weekly points per five-hour point, measured from
   the saved samples (exchange_rate(): the rise of both meters summed over every stretch of
   samples in which neither window reset, so the 24 hours of samples smooth it). Until the
   five-hour meter has risen MIN_RATE_POINTS (30) points in the samples, the cautious default
   DEFAULT_RATE (0.25: a full five-hour window taken as a quarter of the week) applies; it
   errs high, which turns a weekly budget into fewer five-hour points and fewer agents. The
   status bar and prompt line say "default" or "measured". The five-hour target for a window
   is the budget divided by the rate.
3. **Target line and agents:** the target runs from 0 at the week's start to 99.9% at the
   weekly reset. The gap (target minus seven-day used) is measured in windows of budget; the
   agent floor is BASE_AGENTS + KP x gap + KI x the gap's mean over the last five hours of
   samples (a proportional-integral step, as in PID budget pacing), rounded up and held
   between 0 and 16; the agent ceiling is the floor plus 4. While the five-hour window is at
   its ceiling, or, with the week on or ahead of its line, more than 5 points ahead of its
   own line (its target, at most the ceiling, times the window's elapsed share), floor and
   ceiling are 0; while the week is behind its line, the ceiling and the stops on readings
   are the only limits. This replaces the floor of
   max(4, ceil(gap / 2)). hold_lifts_at() gives the moment a hold lifts with no agent
   running, which the Stop hook uses as the latest time a resume may be scheduled for.
4. **Ceiling and catch-up:** agents are held to 75% of the five-hour window, so the operator
   always has room. When the five-hour target needs more, the week is catching up: the
   ceiling becomes 75 plus the points the week is behind its line, at most 95. The reserve
   gives way to reaching 100% but never to zero.
5. **Stops only on readings,** never on a projection (the burn-rate projection, which stopped
   all work for about 3.5 hours on 2026-12-30 from a stale sample next to a fresh one, is
   removed): the five-hour window at 90%, or 97% while catching up or away; the seven-day
   window at 99.5%. When ~/.local/state/russetleaf/usage-threshold holds a whole number from
   1 to 100 (the operator's "agents threshold 70"), that fixed threshold replaces both.
6. **Presence** (brief 293, "Presence: D"; tools/claude_presence.py): present keeps the
   reserve; idle inside working hours halves it (75% becomes 87.5%); away drops it (ceiling
   97%), and a window that fills goes through the usage stop (CLAUDE.md, "Work stops before a
   usage limit and resumes by itself"). Away limits apply only to a window that ends before
   a known return; one still running at the return keeps the present limits. When the
   return falls less than half a window (2.5 hours) after the stopped window's reset, the
   restart is scheduled for the return instead of one minute after the reset, so a fresh
   window starts as the operator returns (restart_time()).

Figures older than 6 hours, a missing record and a window whose reset has passed never stop
the agents and set no floor. The Stop hook, tools/claude_open_items_hook.py, imports
threshold_override(), should_stop(), restart_time(), restart_text(), pace_plan(),
hold_lifts_at(), plan_text(), current_presence() and load_history() from here, so the hook,
the status bar and the prompt line agree, and decisions_section(), decision_items() and
item_key(), so both read open-items.md's ranked items the same way. Both modes always exit 0: a problem here never
blocks the status line or a message.

Usage (from .claude/settings.json):
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" statusline
  python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" prompt
"""
import json
import math
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = str(Path(__file__).resolve().parent)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import claude_presence as presence_mod  # noqa: E402

STATE_DIR = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'
USAGE_FILE = STATE_DIR / 'usage.json'
THRESHOLD_FILE = STATE_DIR / 'usage-threshold'
HISTORY_FILE = STATE_DIR / 'usage-history.json'
NEW_YORK = ZoneInfo('America/New_York')
WINDOW, WEEK = 5 * 3600, 7 * 86400
# Each window: the record's key prefix, its name in messages, and its length in seconds.
WINDOWS = (('five_hour', 'five-hour', WINDOW), ('seven_day', 'seven-day', WEEK))
# Figures older than this never stop the agents: the status line stopped reporting them.
STALE_AFTER = 6 * 3600
# Samples: at most one every SAMPLE_EVERY seconds, the last HISTORY_SPAN seconds kept. A
# window's resets_at counts as moved (a reset) only by more than RESET_TOLERANCE seconds; a
# sample without resets_at marks a reset by a fall of more than RESET_DROP points.
SAMPLE_EVERY, HISTORY_SPAN, RESET_TOLERANCE, RESET_DROP = 60, 24 * 3600, 60, 10.0
# The target line reaches WEEK_AIM per cent at the weekly reset.
WEEK_AIM = 99.9
# The five-hour ceiling for agents: BASE_CEILING, raised while catching up by CATCHUP_GAIN per
# point behind, to at most CATCHUP_MAX; away, AWAY_CEILING.
BASE_CEILING, CATCHUP_GAIN, CATCHUP_MAX, AWAY_CEILING = 75.0, 1.0, 95.0, 97.0
# Stops on readings: the five-hour window at FIVE_STOP, FIVE_STOP_HIGH while catching up or
# away; the seven-day window at WEEK_STOP.
FIVE_STOP, FIVE_STOP_HIGH, WEEK_STOP = 90.0, 97.0, 99.5
DEFAULT_THRESHOLD = FIVE_STOP
# The exchange rate, weekly points per five-hour point: DEFAULT_RATE until the five-hour meter
# has risen MIN_RATE_POINTS in the samples; a measured rate is held within RATE_BOUNDS.
DEFAULT_RATE, MIN_RATE_POINTS, RATE_BOUNDS = 0.25, 30.0, (0.01, 1.0)
# The proportional-integral step: agents = BASE_AGENTS + KP x gap + KI x mean gap (in windows
# of budget) over INTEGRAL_SPAN, the mean held within INTEGRAL_LIMIT; floor 0 to FLOOR_MAX,
# ceiling floor + AGENT_SPAN.
BASE_AGENTS, KP, KI, INTEGRAL_SPAN, INTEGRAL_LIMIT = 4, 4.0, 2.0, 5 * 3600, 2.0
FLOOR_MAX, AGENT_SPAN = 16, 4
# The five-hour window is ahead of its own line by more than PACE_SLACK points: hold. A ceiling or
# line hold is checked again at least every HOLD_RECHECK seconds (hold_lifts_at()).
PACE_SLACK = 5.0
HOLD_RECHECK = 30 * 60
# A return less than RETURN_RESTART seconds after the stopped window's reset sets the restart.
RETURN_RESTART = WINDOW / 2
PRESENT = {'mode': 'present', 'return_at': None, 'why': 'present'}
# The state files the status line's second line reads: the open items (their Decisions
# section), the background tasks tools/claude_tasks_hook.py writes, and the waiting runs the
# Stop hook saves.
OPEN_ITEMS_FILE = 'open-items.md'
TASKS_FILE = 'background-tasks.json'
# Set to 1 by scripts/workstation/rl-console.sh --test for the console's own Claude Code session.
CONSOLE_TEST_ENV = 'RL_CONSOLE_TEST'
# The session rl-console started in pane 1: its ID, then "test=1" or "test=0" (rl-console.sh).
CONSOLE_SESSION_FILE = 'console-session'
CONSOLE_TEST_IGNORED = ('RL_CONSOLE_TEST=1 was ignored: this session is not the one rl-console started '
                        'with --test (~/.local/state/russetleaf/console-session), so every check applies.')
# Set to 1 by scripts/workstation/rl-console.sh, in both builds, for pane 1's Claude Code session
# (quiet-interface console-session risk decision, C, 2027-01-02).
CONSOLE_ENV = 'RL_CONSOLE'
CONSOLE_IGNORED = ('RL_CONSOLE=1 was ignored: this session is not the one rl-console started '
                   '(~/.local/state/russetleaf/console-session), so the Open items, background and Pace '
                   'lines apply.')
WAITING_FILE = 'waiting-runs.json'
DECISIONS_SECTION = re.compile(r'^##\s+Decisions\b', re.IGNORECASE)
NEXT_H2 = re.compile(r'^##\s')
# A ranked item: a top-level list line ("- ", "3. ", "0a1. "), never an indented one.
DECISION_ITEM = re.compile(r'^(?:[-*+]|\d+[a-z0-9]*[.)])\s+(\S.*)$')
EMPHASIS = re.compile(r'\*\*|__|`')
# A background-task list older than this is shown with its age.
TASKS_AGE_SHOWN = 10 * 60
# The `type` values of a background task that count as an agent, here and in the Stop hook
# (tools/claude_open_items_hook.py imports it as AGENT_TYPES): `subagent` and `agent` from the
# documentation (https://code.claude.com/docs/en/hooks#stop-input), and `local_agent`, the type
# Claude Code gives a background agent in its task notices.
AGENT_TASK_TYPES = frozenset({'subagent', 'agent', 'local_agent'})


def threshold_override():
    """Return the operator's fixed threshold ("agents threshold <n>"): the file's whole number
    from 1 to 100, else None, which means the stops on readings apply."""
    try:
        value = int(THRESHOLD_FILE.read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        return None
    return value if 1 <= value <= 100 else None


def threshold():
    """Return the fixed five-hour stop in per cent: the override, else 90."""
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


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def fresh(record, now):
    """True for a record saved less than STALE_AFTER seconds ago."""
    return isinstance(record, dict) and number(record.get('saved_at')) and now - record['saved_at'] <= STALE_AFTER


def live(record, key, now):
    """(used per cent, resets_at) for a window with a figure whose reset is still to come
    (resets_at may be None); (None, None) otherwise."""
    pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
    if not number(pct):
        return None, None
    reset = reset if number(reset) else None
    if reset is not None and reset <= now:
        return None, None
    return float(pct), reset


def load_history():
    """Return the saved samples, [{'t', 'five_hour', 'five_hour_resets_at', 'seven_day',
    'seven_day_resets_at'}], oldest first, or [] (samples saved before 2026-12-30 have no
    resets_at)."""
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [s for s in data if isinstance(s, dict) and number(s.get('t'))] if isinstance(data, list) else []


def record_sample(record, now):
    """Add the record's figures to the history, at most one sample every SAMPLE_EVERY seconds,
    and drop samples older than HISTORY_SPAN."""
    history = [s for s in load_history() if now - s['t'] <= HISTORY_SPAN and s['t'] <= now]
    if history and now - history[-1]['t'] < SAMPLE_EVERY:
        return
    sample = {'t': int(now)}
    for key, _, _ in WINDOWS:
        sample[key] = record.get(f'{key}_used_percentage')
        sample[f'{key}_resets_at'] = record.get(f'{key}_resets_at')
    history.append(sample)
    tmp = HISTORY_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(history) + '\n', encoding='utf-8')
    tmp.replace(HISTORY_FILE)


def moved(before, after):
    return number(before) and number(after) and abs(after - before) > RESET_TOLERANCE


def exchange_rate(history):
    """(weekly points per five-hour point, 'measured' or 'default').

    The samples are split into stretches in which neither window reset (resets_at moved by
    more than RESET_TOLERANCE, or, without resets_at, a fall of more than RESET_DROP); within
    a stretch each meter's rise is its highest reading minus its first, so a stale reading
    below the highest is ignored. The rises are summed over every stretch; below
    MIN_RATE_POINTS of five-hour rise, the default applies."""
    points = sorted((s for s in history if number(s.get('five_hour')) and number(s.get('seven_day'))),
                    key=lambda s: s['t'])
    rise5 = rise7 = 0.0
    stretch = None
    for s in points:
        five, week = float(s['five_hour']), float(s['seven_day'])
        r5, r7 = s.get('five_hour_resets_at'), s.get('seven_day_resets_at')
        new = stretch is None or moved(stretch['r5'], r5) or moved(stretch['r7'], r7) \
            or (not number(r5) and five < stretch['max5'] - RESET_DROP) \
            or (not number(r7) and week < stretch['max7'] - RESET_DROP)
        if new:
            if stretch:
                rise5 += stretch['max5'] - stretch['first5']
                rise7 += stretch['max7'] - stretch['first7']
            stretch = {'r5': r5, 'r7': r7, 'first5': five, 'first7': week, 'max5': five, 'max7': week}
            continue
        stretch['max5'], stretch['max7'] = max(stretch['max5'], five), max(stretch['max7'], week)
        stretch['r5'] = r5 if number(r5) else stretch['r5']
        stretch['r7'] = r7 if number(r7) else stretch['r7']
    if stretch:
        rise5 += stretch['max5'] - stretch['first5']
        rise7 += stretch['max7'] - stretch['first7']
    if rise5 < MIN_RATE_POINTS:
        return DEFAULT_RATE, 'default'
    return min(RATE_BOUNDS[1], max(RATE_BOUNDS[0], rise7 / rise5)), 'measured'


def week_line(reset, now):
    """The target for the seven-day window now: WEEK_AIM x the week's elapsed share."""
    return WEEK_AIM * min(1.0, max(0.0, 1 - (reset - now) / WEEK))


def windows_left(reset, now):
    """Five-hour windows left before the weekly reset (at least a twentieth of one)."""
    return max((reset - now) / WINDOW, 0.05)


def budget(used, reset, now):
    """Weekly points a window: (100 - used) / windows left."""
    return max(0.0, 100 - used) / windows_left(reset, now)


def gap_windows(used, reset, now):
    """The gap between the target line and usage, in windows of budget (positive: behind)."""
    per_window = budget(used, reset, now)
    return (week_line(reset, now) - used) / per_window if per_window > 0 else 0.0


def integral(history, now, reset):
    """The mean gap in windows over the last INTEGRAL_SPAN seconds of samples, held within
    INTEGRAL_LIMIT; 0 without samples. A sample without its own weekly reset uses reset."""
    gaps = []
    for s in history:
        if not number(s.get('seven_day')) or not now - INTEGRAL_SPAN <= s['t'] <= now:
            continue
        sample_reset = s.get('seven_day_resets_at') if number(s.get('seven_day_resets_at')) else reset
        if sample_reset <= s['t']:
            continue
        gaps.append(gap_windows(float(s['seven_day']), sample_reset, s['t']))
    if not gaps:
        return 0.0
    return min(INTEGRAL_LIMIT, max(-INTEGRAL_LIMIT, sum(gaps) / len(gaps)))


def effective_mode(presence, five_reset):
    """The presence mode for the current five-hour window: away applies only to a window that
    ends before a known return (or when the return is unknown)."""
    mode = (presence or PRESENT).get('mode', 'present')
    back = (presence or {}).get('return_at')
    if mode == 'away' and number(back) and number(five_reset) and five_reset > back:
        return 'present'
    return mode if mode in ('present', 'idle', 'away') else 'present'


def pace_plan(record, history, now, presence=None):
    """The pacing plan as a dict, or None without fresh seven-day figures. Keys: week, line,
    gap (points), windows_left, budget, rate, rate_source, five_target, catching_up, mode,
    ceiling, five_stop, five, five_line, hold, agents_floor, agents_ceiling."""
    if not fresh(record, now):
        return None
    week, week_reset = live(record, 'seven_day', now)
    if week is None or week_reset is None:
        return None
    five, five_reset = live(record, 'five_hour', now)
    mode = effective_mode(presence, five_reset)
    rate, source = exchange_rate(history or [])
    per_window = budget(week, week_reset, now)
    five_target = per_window / rate
    line = week_line(week_reset, now)
    gap = line - week
    catching_up = five_target > BASE_CEILING
    if mode == 'away':
        ceiling = AWAY_CEILING
    else:
        ceiling = min(CATCHUP_MAX, BASE_CEILING + CATCHUP_GAIN * max(0.0, gap)) if catching_up else BASE_CEILING
        if mode == 'idle':
            ceiling = min(AWAY_CEILING, 100 - (100 - ceiling) / 2)
    five_stop = FIVE_STOP_HIGH if catching_up or mode == 'away' else FIVE_STOP
    step = BASE_AGENTS + KP * gap_windows(week, week_reset, now) + KI * integral(history or [], now, week_reset)
    floor = min(FLOOR_MAX, max(0, math.ceil(step)))
    five_line, hold, hold_kind = None, None, None
    if five is not None:
        elapsed = min(1.0, max(0.0, 1 - (five_reset - now) / WINDOW)) if five_reset is not None else 1.0
        five_line = min(ceiling, five_target) * elapsed
        if five >= ceiling:
            hold, hold_kind = f'the five-hour window is at its {ceiling:.0f}% ceiling', 'ceiling'
        elif gap <= 0 and five > five_line + PACE_SLACK:
            # The line hold applies only while the week is on or ahead of its line; behind it,
            # the ceiling and the stops on readings are the only limits.
            hold, hold_kind = f'the five-hour window is ahead of its line ({five_line:.0f}%)', 'line'
    if per_window <= 0:
        hold, hold_kind = 'the week is used up', 'week'
    if hold:
        floor = 0
    return {'week': week, 'line': line, 'gap': gap, 'windows_left': windows_left(week_reset, now),
            'budget': per_window, 'rate': rate, 'rate_source': source, 'five_target': five_target,
            'catching_up': catching_up, 'mode': mode, 'ceiling': ceiling, 'five_stop': five_stop,
            'five': five, 'five_line': five_line, 'hold': hold, 'hold_kind': hold_kind,
            'agents_floor': floor, 'agents_ceiling': 0 if hold else min(FLOOR_MAX, floor + AGENT_SPAN)}


def presence_changes_at(now):
    """The next time the operator's presence can change by the clock, in Unix seconds, or None:
    the schedule's next start or end of working hours (presence.toml), or the override's
    `until`. The idle threshold is not a clock time; HOLD_RECHECK covers it."""
    try:
        times = [presence_mod.next_boundary(presence_mod.load_schedule(), now)]
        override = presence_mod.read_override(now)
        if override and number(override.get('until')):
            times.append(override['until'])
    except Exception:  # noqa: BLE001 - an unknown change leaves the re-check cap
        return None
    times = [t for t in times if number(t) and t > now]
    return min(times) if times else None


def hold_lifts_at(record, history, now, presence=None):
    """When the plan's hold lifts, or must be checked again, in Unix seconds, if no agent adds
    to the five-hour meter; None when the plan does not hold (or has no plan) or the time cannot
    be known (no reset time).

    - The week is used up: the seven-day reset.
    - The five-hour window at its ceiling: the five-hour reset.
    - The five-hour window ahead of its line: the moment the line, min(ceiling, five-hour
      target) x the window's elapsed share, comes within PACE_SLACK of the reading, that is,
      when the elapsed share reaches (five - PACE_SLACK) / min(ceiling, five-hour target),
      or earlier if the week falls behind its target line first (which ends the line hold);
      never later than the five-hour reset.

    The ceiling and the line can rise before then (away at the end of working hours raises the
    ceiling to 97%, idle to 87.5%; catching up raises it with the gap; the target grows as the
    windows left shrink), so for those two holds the time is never later than the next presence
    change by the clock (presence_changes_at()) or HOLD_RECHECK from now."""
    plan = pace_plan(record, history, now, presence)
    if not plan or not plan['hold']:
        return None
    if plan['hold_kind'] == 'week':
        return live(record, 'seven_day', now)[1]
    five_reset = live(record, 'five_hour', now)[1]
    if five_reset is None:
        return None
    lifts = five_reset
    pace = min(plan['ceiling'], plan['five_target'])
    if plan['hold_kind'] == 'line' and pace > 0:
        share = (plan['five'] - PACE_SLACK) / pace
        if share < 1:
            lifts = five_reset - WINDOW * (1 - share)
        week_reset = live(record, 'seven_day', now)[1]
        if week_reset is not None:
            # The week's target line passes the week's reading (gap above 0) at this moment.
            lifts = min(lifts, week_reset - WEEK * (1 - plan['week'] / WEEK_AIM))
    times = [five_reset, lifts, now + HOLD_RECHECK, presence_changes_at(now)]
    return int(max(now, min(t for t in times if t is not None)))


def five_stop_for(plan, presence, five_reset):
    """The five-hour stop: the plan's, else 97% away and 90% otherwise."""
    if plan:
        return plan['five_stop']
    return FIVE_STOP_HIGH if effective_mode(presence, five_reset) == 'away' else FIVE_STOP


def should_stop(record, history, now, threshold_override=None, presence=None):
    """[(name, resets_at, window start, basis)] for each window that calls for the stop now,
    on its reading alone: the five-hour window at its stop (90%, or 97% while catching up or
    away), the seven-day window at 99.5%, or either at the operator's threshold. Empty for no
    record, a record older than STALE_AFTER, and a window whose reset has passed."""
    if not fresh(record, now):
        return []
    plan = pace_plan(record, history, now, presence)
    due = []
    for key, name, length in WINDOWS:
        pct, reset = live(record, key, now)
        if pct is None:
            continue
        if threshold_override is not None:
            limit, why = threshold_override, f'the threshold of {threshold_override}%'
        elif key == 'five_hour':
            limit = five_stop_for(plan, presence, reset)
            mode = plan['mode'] if plan else effective_mode(presence, reset)
            note = ' (away)' if mode == 'away' else ' (catching up)' if limit == FIVE_STOP_HIGH else ''
            why = f'the {limit:.0f}% stop{note}'
        else:
            limit, why = WEEK_STOP, f'the {WEEK_STOP}% stop'
        if pct >= limit:
            due.append((name, reset, (reset if reset is not None else now) - length,
                        f'{pct:.0f}% used, at or above {why}'))
    return due


def restart_time(due, presence=None):
    """When to restart after a stop: one minute after the later reset, or the operator's known
    return when it falls less than RETURN_RESTART after that reset; None without a reset."""
    resets = [reset for _, reset, _, _ in due if reset is not None]
    if not resets:
        return None
    later = max(resets)
    back = (presence or {}).get('return_at') if (presence or {}).get('mode') == 'away' else None
    if number(back) and later < back < later + RETURN_RESTART:
        return int(back)
    return later + 60


def restart_text(due, presence=None):
    """The restart's time in words, for the stop messages."""
    when = restart_time(due, presence)
    if when is None:
        return 'for one minute after the window resets'
    later = max(reset for _, reset, _, _ in due if reset is not None)
    if when != later + 60:
        return (f'for {ny_time(when, with_date=True)} New York, the operator\'s known return, so a fresh '
                f'five-hour window starts then (the later reset is {ny_time(later, with_date=True)})')
    return (f'for {ny_time(when, with_date=True)} New York, one minute after '
            f'{ny_time(later, with_date=True)}, the later reset of the windows that call for it')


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


def current_presence(now, transcript=None):
    """The operator's presence (tools/claude_presence.py); present on any failure."""
    try:
        return presence_mod.presence(now, transcript)
    except Exception:  # noqa: BLE001 - presence fails toward "present", the safe side
        return dict(PRESENT)


def pace_arrow(used, line, slack):
    """▼ behind the line by more than slack, ▲ ahead by more, = on pace."""
    if used < line - slack:
        return '▼'
    if used > line + slack:
        return '▲'
    return '='


def pace_segment(plan):
    """The status bar's pacing segment, or '' without a plan."""
    if not plan:
        return ''
    arrow = pace_arrow(plan['week'], plan['line'], plan['budget'])
    parts = [f'Pace 7d U{plan["week"]:.0f}%/L{plan["line"]:.0f}% {arrow}',
             f'budget {plan["budget"]:.1f}%/window', f'rate {plan["rate"]:.2f} {plan["rate_source"]}',
             f'5h C{plan["ceiling"]:.0f}%' + (' catch-up' if plan['catching_up'] else ''),
             f'agents {plan["agents_floor"]}-{plan["agents_ceiling"]}', plan['mode']]
    return ' · '.join(parts)


def stop_segment(plan, override):
    """The status bar's stop segment: "stop at <n>%" with the override, else both stops."""
    if override is not None:
        return f'stop at {override}%'
    five = plan['five_stop'] if plan else FIVE_STOP
    return f'stop 5h {five:.0f}% · 7d {WEEK_STOP}%'


def status_line(record, limit, now=None, history=None, presence=None):
    """Return the status bar's line; with now, it includes the pacing segment. limit is the
    override, or None for the stops on readings."""
    if not record:
        return f'usage: not yet reported · {stop_segment(None, limit)}'
    parts = []
    pct, reset = record.get('five_hour_used_percentage'), record.get('five_hour_resets_at')
    if pct is not None:
        parts.append(f'5h {pct:.0f}%' + (f' (resets {ny_time(reset)})' if reset else ''))
    pct, reset = record.get('seven_day_used_percentage'), record.get('seven_day_resets_at')
    if pct is not None:
        parts.append(f'7d {pct:.0f}%' + (f' (resets {ny_time(reset, with_date=True)})' if reset else ''))
    plan = None
    if now is not None:
        plan = pace_plan(record, load_history() if history is None else history, now, presence)
    segment = pace_segment(plan)
    if segment:
        parts.append(segment)
    parts.append(stop_segment(plan, limit))
    return ' · '.join(parts)


def plan_text(plan):
    """The pacing plan in words, for the prompt line and the hook's messages."""
    if not plan:
        return 'no pacing plan (no fresh seven-day figures)'
    text = (f'seven-day {plan["week"]:.0f}% used against a target line of {plan["line"]:.0f}% '
            f'({abs(plan["gap"]):.0f} points {"behind" if plan["gap"] >= 0 else "ahead"}); budget '
            f'{plan["budget"]:.1f} weekly points a window over {plan["windows_left"]:.1f} windows left; '
            f'exchange rate {plan["rate"]:.2f} weekly points per five-hour point ({plan["rate_source"]}); '
            f'five-hour ceiling {plan["ceiling"]:.0f}%' + (' (catching up)' if plan['catching_up'] else ''))
    if plan['five'] is not None:
        text += f', five-hour {plan["five"]:.0f}% used against its line of {plan["five_line"]:.0f}%'
    text += f'; {plan["mode"]}'
    if plan['hold']:
        text += f'; holding: {plan["hold"]}'
    return text + f'; agents: floor {plan["agents_floor"]}, ceiling {plan["agents_ceiling"]}'


def stop_rule(limit, plan=None):
    """The prompt line's statement of the stop rule, for the override or None."""
    if limit is not None:
        return f'threshold {limit}% (applies to each window).'
    five = plan['five_stop'] if plan else FIVE_STOP
    return (f'stops on readings only: five-hour at {five:.0f}%, seven-day at {WEEK_STOP}%; start no '
            'agent while those running reach the agent ceiling.')


def prompt_context(record, limit, now, history=None, presence=None):
    """Return the line added to Claude's context before each message; limit is the override, or
    None for the stops on readings."""
    if not record:
        return ('Usage: no figures saved yet (the status line saves them after the session\'s first '
                f'response). {stop_rule(limit)}')
    history = load_history() if history is None else history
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
    record = dict(record, saved_at=record.get('saved_at', now))
    plan = pace_plan(record, history, now, presence)
    due = should_stop(record, history, now, limit, presence)
    line = ('Usage: ' + '; '.join(parts) + f'; saved {age} min ago; pacing: {plan_text(plan)}; '
            + stop_rule(limit, plan))
    if due:
        line += (f' STOP DUE ({", ".join(name for name, _, _, _ in due)}): '
                 f'{"; ".join(basis for _, _, _, basis in due)}. Stop every background '
                 f'agent now (each commits and pushes), push the resume point, and schedule the restart '
                 f'{restart_text(due, presence)}.')
    return line


def decisions_section(path=None):
    """The Decisions section of ~/.local/state/russetleaf/open-items.md (the lines under its
    "## Decisions" heading, up to the next "## " heading), or None when the file cannot be read
    or has no such section."""
    try:
        lines = Path(path or STATE_DIR / OPEN_ITEMS_FILE).read_text(encoding='utf-8').splitlines()
    except (OSError, ValueError):
        return None
    found, inside = [], False
    for line in lines:
        if DECISIONS_SECTION.match(line):
            inside = True
        elif inside and NEXT_H2.match(line):
            break
        elif inside:
            found.append(line)
    return '\n'.join(found) if inside else None


def decision_items(section):
    """The ranked items of a Decisions section: the text of each top-level list line, in order."""
    return [found.group(1) for found in map(DECISION_ITEM.match, (section or '').splitlines()) if found]


def item_key(text):
    """An item's text without emphasis and with its spaces collapsed, at most 200 characters,
    so that a change of markup alone is no change."""
    return ' '.join(EMPHASIS.sub('', text).split())[:200]


def item_title(text, limit=60):
    """An item's title: its text up to the first " (", ": ", "; " or ". ", at most limit
    characters."""
    title = item_key(text)
    cut = min((title.find(mark) for mark in (' (', ': ', '; ', '. ') if mark in title), default=len(title))
    title = title[:cut].strip()
    return title if len(title) <= limit else title[:limit - 1].rstrip() + '…'


def read_state_json(name):
    """A JSON file in the state folder, or None."""
    try:
        return json.loads((STATE_DIR / name).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def tasks_segment(now):
    """The agents segment, "agents 3 running (2 prep, 1 reviewer)", from background-tasks.json
    (tools/claude_tasks_hook.py; sessions saved within STALE_AFTER; tasks whose type is one of
    AGENT_TASK_TYPES), with the list's age when it
    is TASKS_AGE_SHOWN or older; '' when there is no list."""
    data = read_state_json(TASKS_FILE)
    sessions = data.get('sessions') if isinstance(data, dict) else None
    if not isinstance(sessions, dict):
        return ''
    kinds, newest = {}, None
    for session in sessions.values():
        saved = session.get('saved_at') if isinstance(session, dict) else None
        if not isinstance(saved, (int, float)) or now - saved > STALE_AFTER:
            continue
        newest = saved if newest is None else max(newest, saved)
        for task in session.get('tasks') or []:
            if isinstance(task, dict) and task.get('type') in AGENT_TASK_TYPES:
                kind = str(task.get('agent_type') or 'agent')
                kinds[kind] = kinds.get(kind, 0) + 1
    if newest is None:
        return ''
    total = sum(kinds.values())
    detail = ', '.join(f'{count} {kind}' for kind, count in sorted(kinds.items(), key=lambda pair: (-pair[1], pair[0])))
    age = now - newest
    notes = [part for part in (detail, f'{age / 60:.0f} min old' if age >= TASKS_AGE_SHOWN else '') if part]
    return f'agents {total} running' + (f' ({"; ".join(notes)})' if notes else '')


def activity_line(now):
    """The status line's second line: the agents running, the count of ranked decisions, the
    approvals waiting and the first item's title, each left out when its file cannot be read;
    '' when none can."""
    parts = []
    segment = tasks_segment(now)
    if segment:
        parts.append(segment)
    section = decisions_section()
    items = decision_items(section)
    if section is not None:
        parts.append(f'decisions {len(items)}')
    waiting = read_state_json(WAITING_FILE)
    if isinstance(waiting, dict) and isinstance(waiting.get('runs'), list):
        parts.append(f'approvals waiting {len(waiting["runs"])}')
    if items:
        parts.append(f'next: {item_title(items[0])}')
    return ' · '.join(parts)


def console_session_record():
    """(session ID, flag) from STATE_DIR/console-session, the flag being its second line
    ("test=1" or "test=0", "" when absent); (None, None) when the file is missing, unreadable or
    empty. Shared by this module's prompt hook and tools/claude_open_items_hook.py."""
    try:
        with open(STATE_DIR / CONSOLE_SESSION_FILE, encoding='utf-8') as handle:
            lines = handle.read().splitlines()
    except (OSError, ValueError):
        return None, None
    session = lines[0].strip() if lines else ''
    if not session:
        return None, None
    return session, (lines[1].strip() if len(lines) > 1 else '')


def console_state(session_id):
    """Whether this is the session rl-console started in pane 1, either build (quiet-interface
    decision 2 as changed on 2027-01-02, narrowed by the console-session risk decision, C,
    2027-01-02): None when RL_CONSOLE is not exactly "1" in this process's environment;
    'console' when it is and session_id equals the first line of console-session; otherwise
    'ignored' (the caller says the variable was ignored, CONSOLE_IGNORED). A missing, empty or
    unreadable file is 'ignored'. Both conditions are needed: the launcher sets the variable for
    pane 1, and an agent cannot set it for a session already running, so a forged file alone
    changes nothing; defense in depth, since an agent can still edit the hooks."""
    if os.environ.get(CONSOLE_ENV) != '1':
        return None
    session, _ = console_session_record()
    if session and isinstance(session_id, str) and session_id.strip() == session:
        return 'console'
    return 'ignored'


def is_console_session(session_id):
    """True when session_id is the session rl-console started in pane 1 (either build) and
    RL_CONSOLE=1 is set (console_state())."""
    return console_state(session_id) == 'console'


def console_test_state(session_id):
    """The console test session's exemption (quiet-interface decision 6, B, 2027-01-02): None
    when RL_CONSOLE_TEST is not exactly "1"; 'exempt' when it is, session_id equals the first
    line of console-session and its second line is "test=1"; otherwise 'ignored', and the
    session gets every check (the caller says the variable was ignored, CONSOLE_TEST_IGNORED).
    A missing or unreadable file is 'ignored'. Defense in depth: an agent that can write the
    state folder can still write the file."""
    if os.environ.get(CONSOLE_TEST_ENV) != '1':
        return None
    session, flag = console_session_record()
    if session and isinstance(session_id, str) and session_id.strip() == session and flag == 'test=1':
        return 'exempt'
    return 'ignored'


def read_payload():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        payload = {}
    return payload if isinstance(payload, dict) else {}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    now = time.time()
    try:
        if mode == 'statusline':
            payload = read_payload()
            presence_mod.ensure_schedule()
            record = save(payload, now) or load()
            print(status_line(record, threshold_override(), now,
                              presence=current_presence(now, payload.get('transcript_path'))))
            second = activity_line(now)
            if second:
                print(second)
        elif mode == 'prompt':
            payload = read_payload()
            test = console_test_state(payload.get('session_id'))
            if test == 'exempt':
                return 0
            context = prompt_context(load(), threshold_override(), now,
                                     presence=current_presence(now, payload.get('transcript_path')))
            if test == 'ignored':
                context = CONSOLE_TEST_IGNORED + '\n' + context
            print(json.dumps({'hookSpecificOutput': {
                'hookEventName': 'UserPromptSubmit', 'additionalContext': context}}))
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
