#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code pacing: tell whether the operator is present, idle or away.

The pacing in tools/claude_usage.py keeps an interactive reserve in the five-hour window only
while the operator is there to use it (brief 293, "Presence: D", answered 2026-12-30). Three
layers decide it, the first that applies winning:

1. **The operator's command,** written by the agent to
   ~/.local/state/russetleaf/presence-override (JSON: mode, until, set_at):
   "away" (away until "back", return time unknown), "away until HH:MM" (away until the next
   HH:MM in New York time, the known return) and "back" (present until the schedule next
   changes, a start or an end of working hours, so it clears an "away" or overrides the
   schedule for an evening). An override whose
   `until` has passed is ignored.
2. **The schedule,** ~/.local/state/russetleaf/presence.toml: working hours in New York time
   (America/New_York, ADR 1062), one "HH:MM-HH:MM" range for weekdays and one for weekends
   ("" for none that day, an end of 24:00 allowed). Outside them the operator is away and the
   return time is the next start. A missing or unreadable file means the default, 08:00-23:00
   every day; `ensure_schedule()` writes the default file, with a comment asking the operator
   to set their own hours, when none exists.
3. **Idle detection,** inside working hours only: GNOME Mutter's idle time
   (`org.gnome.Mutter.IdleMonitor.GetIdletime` on the session bus, read with `gdbus`, in
   milliseconds; https://gitlab.gnome.org/GNOME/mutter, data/dbus-interfaces/
   org.gnome.Mutter.IdleMonitor.xml) and the time since the operator's last message in the
   session's transcript. When both are 30 minutes or more (Slack's away time), the operator is
   idle: the return time is unknown, so the reserve is halved rather than dropped. logind's
   IdleHint is never read, since tools/claude_agents_inhibit.py's idle inhibitor may hold it.

Every failure fails toward "present", the safe side: a `gdbus` call that fails, times out or
prints something unexpected, and a transcript that is missing, unreadable or holds no operator
message in its last 4 MiB, each count as activity just now. A broken override file is ignored.

presence() returns {'mode': 'present' | 'idle' | 'away', 'return_at': Unix seconds or None,
'why': text for messages}. The return time, when known, goes to the stop logic in
tools/claude_usage.py, so a fresh five-hour window starts near the operator's return.

Usage (the agent runs these on the operator's commands "away", "away until HH:MM" and "back"):
  python3 tools/claude_presence.py away
  python3 tools/claude_presence.py away HH:MM
  python3 tools/claude_presence.py back
  python3 tools/claude_presence.py status
"""
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo('America/New_York')
# Idle after 30 minutes of no input and no message (Slack: "You're set to away after 30 minutes
# of desktop inactivity", https://slack.com/help/articles/201864558).
IDLE_AFTER = 30 * 60
DEFAULT_HOURS = {'weekdays': '08:00-23:00', 'weekends': '08:00-23:00'}
DEFAULT_SCHEDULE = '''\
# Working hours for the pacing of background agents (tools/claude_presence.py), in New York
# time (America/New_York). These are the defaults: set your own hours. Outside them the agents
# run in away mode, with no interactive reserve in the five-hour window.
# Each value is "HH:MM-HH:MM" (an end of 24:00 allowed), or "" for no working hours that day.
[hours]
weekdays = "08:00-23:00"
weekends = "08:00-23:00"
'''
GDBUS = ['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.IdleMonitor',
         '--object-path', '/org/gnome/Mutter/IdleMonitor/Core',
         '--method', 'org.gnome.Mutter.IdleMonitor.GetIdletime']
GDBUS_TIMEOUT = 3
IDLE_REPLY = re.compile(r'^\(uint64 (\d+),\)$')
RANGE = re.compile(r'^([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]|24):([0-5]\d)$')
CLOCK = re.compile(r'^([01]?\d|2[0-3]):([0-5]\d)$')
TRANSCRIPT_TAIL = 4 * 1024 * 1024
AGENT_ORIGINS = {'task-notification', 'peer'}
AGENT_TURN_ORIGINS = {'task_notification', 'peer'}
AGENT_PREFIX = re.compile(r'\s*<(task-notification|agent-message)\b')


def state_dir():
    """~/.local/state/russetleaf, read from XDG_STATE_HOME on each call."""
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'


def schedule_path():
    return state_dir() / 'presence.toml'


def override_path():
    return state_dir() / 'presence-override'


def parse_range(text):
    """(start, end) in minutes after midnight for "HH:MM-HH:MM", None for "" (no hours);
    ValueError for anything else, or an end not after the start."""
    text = text.strip()
    if not text:
        return None
    found = RANGE.match(text)
    if not found:
        raise ValueError(text)
    start = int(found.group(1)) * 60 + int(found.group(2))
    end = int(found.group(3)) * 60 + int(found.group(4))
    if end <= start or end > 24 * 60:
        raise ValueError(text)
    return start, end


def default_schedule():
    return {kind: parse_range(text) for kind, text in DEFAULT_HOURS.items()}


def load_schedule(path=None):
    """{'weekdays': range, 'weekends': range} from presence.toml; the default for a missing or
    unreadable file, and for any value that does not parse."""
    try:
        data = tomllib.loads(Path(path or schedule_path()).read_text(encoding='utf-8'))
        hours = data.get('hours')
        if not isinstance(hours, dict):
            return default_schedule()
        return {kind: parse_range(str(hours.get(kind, DEFAULT_HOURS[kind]))) for kind in DEFAULT_HOURS}
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        return default_schedule()


def ensure_schedule():
    """Write the default presence.toml when none exists; never raises."""
    path = schedule_path()
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(DEFAULT_SCHEDULE, encoding='utf-8')
    except OSError:
        pass


def periods(schedule, now, days=8):
    """The working periods [(start, end)] in Unix seconds from yesterday for `days` days."""
    here = datetime.fromtimestamp(now, NEW_YORK)
    found = []
    for offset in range(-1, days):
        day = (here + timedelta(days=offset)).date()
        hours = schedule.get('weekdays' if day.weekday() < 5 else 'weekends')
        if not hours:
            continue
        midnight = datetime(day.year, day.month, day.day, tzinfo=NEW_YORK)
        start = midnight + timedelta(minutes=hours[0])
        end = midnight + timedelta(minutes=hours[1])
        found.append((start.timestamp(), end.timestamp()))
    return found


def in_hours(schedule, now):
    return any(start <= now < end for start, end in periods(schedule, now))


def next_start(schedule, now):
    """The next start of working hours after now, or None when the schedule has none."""
    starts = [start for start, _ in periods(schedule, now) if start > now]
    return min(starts) if starts else None


def next_boundary(schedule, now):
    """The next time the schedule changes (a start or an end of working hours), or None."""
    times = [t for period in periods(schedule, now) for t in period if t > now]
    return min(times) if times else None


def read_override(now):
    """The operator's override {'mode', 'until', 'set_at'} when it is valid and has not
    expired, otherwise None."""
    try:
        data = json.loads(override_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('mode') not in ('away', 'back'):
        return None
    until = data.get('until')
    if until is not None and (not isinstance(until, (int, float)) or until <= now):
        return None
    return data


def write_override(mode, until, now):
    path = override_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps({'mode': mode, 'until': until, 'set_at': int(now)}) + '\n', encoding='utf-8')
    tmp.replace(path)


def next_clock(text, now):
    """Unix seconds of the next HH:MM in New York time after now; ValueError for a bad time."""
    found = CLOCK.match(text.strip())
    if not found:
        raise ValueError(text)
    here = datetime.fromtimestamp(now, NEW_YORK)
    when = here.replace(hour=int(found.group(1)), minute=int(found.group(2)), second=0, microsecond=0)
    if when.timestamp() <= now:
        when = (here + timedelta(days=1)).replace(hour=int(found.group(1)), minute=int(found.group(2)),
                                                  second=0, microsecond=0)
    return int(when.timestamp())


def mutter_idle_seconds(run=subprocess.run):
    """Seconds since the last keyboard or pointer input, from GNOME Mutter, or None on any
    failure (the caller treats None as input just now)."""
    try:
        result = run(GDBUS, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                     timeout=GDBUS_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if result.returncode != 0:
        return None
    found = IDLE_REPLY.match((result.stdout or '').strip())
    return int(found.group(1)) / 1000 if found else None


def is_operator_message(entry):
    """True for the operator's own prompt: a user entry with text that no notice, agent or
    system reminder wrote. A source that cannot be told counts as the operator's (present)."""
    if not isinstance(entry, dict) or entry.get('type') != 'user' or entry.get('isMeta') is True:
        return False
    content = (entry.get('message') or {}).get('content')
    if isinstance(content, str):
        texts = [content]
    elif isinstance(content, list):
        texts = [b.get('text') or '' for b in content if isinstance(b, dict) and b.get('type') == 'text']
    else:
        return False
    if not texts:
        return False
    origin = entry.get('origin')
    if isinstance(origin, dict) and origin.get('kind') in AGENT_ORIGINS:
        return False
    if entry.get('turnOrigin') in AGENT_TURN_ORIGINS:
        return False
    return not any(AGENT_PREFIX.match(text) for text in texts)


def entry_time(entry):
    stamp = entry.get('timestamp')
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def last_operator_message(path):
    """Unix seconds of the operator's last message in the transcript's last 4 MiB, or None
    when the transcript cannot be read or none is found there."""
    if not path:
        return None
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - TRANSCRIPT_TAIL))
            data = f.read().decode('utf-8', errors='replace')
    except OSError:
        return None
    last = None
    for line in data.splitlines():
        if '"user"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if is_operator_message(entry):
            when = entry_time(entry)
            if when is not None:
                last = when if last is None else max(last, when)
    return last


def is_idle(now, transcript=None, idle_seconds=mutter_idle_seconds):
    """True only when Mutter reports 30 minutes or more without input and the operator's last
    message is 30 minutes old or more; any reading that fails counts as present. The
    transcript is read first, so a recent message needs no `gdbus` call."""
    last = last_operator_message(transcript)
    if last is None or now - last < IDLE_AFTER:
        return False
    seconds = idle_seconds()
    return seconds is not None and seconds >= IDLE_AFTER


def presence(now, transcript=None, idle_seconds=mutter_idle_seconds, schedule=None):
    """{'mode', 'return_at', 'why'}: the override, else the schedule, else idle detection."""
    schedule = load_schedule() if schedule is None else schedule
    override = read_override(now)
    if override and override['mode'] == 'away':
        until = override.get('until')
        why = f'away until {ny(until)} (command)' if until else 'away (command, until "back")'
        return {'mode': 'away', 'return_at': until, 'why': why}
    back = bool(override and override['mode'] == 'back')
    if not back and not in_hours(schedule, now):
        start = next_start(schedule, now)
        why = f'away outside working hours, back {ny(start)}' if start else 'away (no working hours)'
        return {'mode': 'away', 'return_at': start, 'why': why}
    if is_idle(now, transcript, idle_seconds):
        return {'mode': 'idle', 'return_at': None, 'why': 'idle 30 minutes in working hours'}
    return {'mode': 'present', 'return_at': None, 'why': 'present (command)' if back else 'present'}


def ny(seconds):
    return datetime.fromtimestamp(seconds, NEW_YORK).strftime('%Y-%m-%d %H:%M') + ' New York'


def command(args, now):
    """Run one command ("away", "away HH:MM", "back", "status"); return (exit code, message)."""
    if args[:1] == ['away'] and len(args) <= 2:
        until = None
        if len(args) == 2:
            try:
                until = next_clock(args[1], now)
            except ValueError:
                return 2, f'not a time (HH:MM, New York): {args[1]}'
        write_override('away', until, now)
        return 0, f'Away until {ny(until)}.' if until else 'Away until "back".'
    if args == ['back']:
        until = next_boundary(load_schedule(), now)
        write_override('back', int(until) if until else None, now)
        return 0, f'Back; present until {ny(until)}.' if until else 'Back.'
    if args == ['status']:
        return 0, presence(now)['why']
    return 2, 'usage: claude_presence.py away [HH:MM] | back | status'


def main():
    ensure_schedule()
    try:
        code, message = command(sys.argv[1:], time.time())
    except OSError as err:
        code, message = 1, f'claude_presence: {err}'
    print(message, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main())
