#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Whether a day is its month's first working day, in New York time, for the monthly budget review.

The operator reviews the project's budgets on the first working day of each month ([ADR
1072](../docs/phase-1-russetleaf-dev/adr/1072-project-budgets.md), decision 6, as refined by the
operator on 2027-01-01: "reviewed the first working day of each month", always the first open
item). A working day is Monday to Friday and not a United States federal holiday, as observed:
a holiday on a Saturday is observed on the Friday before it, and one on a Sunday on the Monday
after it (OPM, "Federal Holidays", read 2027-01-01: 5 U.S.C. 6103(b) for a Saturday,
Executive Order 11582 for a Sunday). Times are New York time (ADR 1062), so the day is the one the operator
sees, whatever the machine's zone.

Only the federal holidays that can fall in days 1 to 7 of a month can move the first working
day, and only these are counted:

- **New Year's Day,** January 1: observed on Monday, January 2, when it falls on a Sunday, which
  makes Tuesday, January 3 the month's first working day; when it falls on a Saturday it is
  observed on Friday, December 31 of the year before, which is not in days 1 to 7, and
  January's first working day is Monday, January 3.
- **Labor Day,** the first Monday of September, always in days 1 to 7.
- **Independence Day,** July 4, counted for completeness though it never changes the result:
  July 4, or July 3 or July 5 when observed, can be the first working day only if every day
  before it is a weekend or a holiday, and at most two of July 1 to 3 are weekend days, so July
  1, 2 or 3 is always an earlier working day.

No other federal holiday falls in days 1 to 7 (Birthday of Martin Luther King, Jr. and
Washington's Birthday are the third Mondays of January and February, Columbus Day the second
Monday of October, Memorial Day the last Monday of May, Thanksgiving the fourth Thursday of
November; Juneteenth, Veterans Day and Christmas Day are fixed on the 19th, the 11th and the
25th, and their observed days stay outside the first week).

Used in two places:

- **The reminder:** `rl-reminder-budget-review.timer` fires at 08:00 New York time on each
  weekday from the 1st to the 7th, since systemd's `OnCalendar=` cannot express holidays, and
  its service runs this program, installed by the setup script as
  `~/.local/bin/rl-first-working-day`, as its `ExecCondition=`: exit 0 on a working day from the
  month's first working day through day 7 while the month's review is not recorded as done
  (notify_today()), so the notification is shown, also on the next weekday when the workstation
  was off on the first working day; exit 1 on the other days, which systemd treats as a skipped
  run, not a failure; and exit 255 on an unexpected error, which marks the unit failed.
- **The open-items hook:** `tools/claude_open_items_hook.py` imports `review_due()` to put the
  month's budget review first in every reply's Open items while it is due.

Usage: `rl-first-working-day [--date YYYY-MM-DD]` exits 0 or 1 as above (the date defaults to
today in New York); `rl-first-working-day --record-done [--date YYYY-MM-DD]` writes the month
(`YYYY-MM`) to `~/.local/state/russetleaf/budget-review-done` (under `XDG_STATE_HOME` when set),
which records the month's review as done and ends the hook's rule and the reminder until the
next month. The agent runs it only after the operator says in chat that the month's review is
done, never on its own to clear the hook's check (CLAUDE.md, "State files").
"""
import os
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo('America/New_York')
DONE_FILE = 'budget-review-done'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December')


def observed(day):
    """The day a federal holiday on `day` is observed: Friday for a Saturday, Monday for a Sunday."""
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def first_monday(year, month):
    """The first Monday of the month."""
    first = date(year, month, 1)
    return first + timedelta(days=(7 - first.weekday()) % 7)


def holidays(year):
    """The observed federal holidays in `year` among those that can fall in a month's days 1 to 7,
    with the next New Year's Day when it is observed on December 31."""
    found = {observed(date(year, 1, 1)), observed(date(year + 1, 1, 1)), observed(date(year, 7, 4)),
             first_monday(year, 9)}
    return {day for day in found if day.year == year}


def is_working_day(day):
    """Monday to Friday and not an observed federal holiday of those above."""
    return day.weekday() < 5 and day not in holidays(day.year)


def first_working_day(year, month):
    """The month's first working day."""
    day = date(year, month, 1)
    while not is_working_day(day):
        day += timedelta(days=1)
    return day


def is_first_working_day(day):
    """True when `day` is its month's first working day."""
    return day == first_working_day(day.year, day.month)


def today(now=None):
    """The date in New York at Unix time `now` (default: the current time)."""
    return datetime.fromtimestamp(now, ZONE).date() if now is not None else datetime.now(ZONE).date()


def month_key(day):
    """The month as recorded in the done file: YYYY-MM."""
    return f'{day.year:04d}-{day.month:02d}'


def month_label(day):
    """The month as the open item names it: January 2027."""
    return f'{MONTHS[day.month - 1]} {day.year}'


def done_path():
    """~/.local/state/russetleaf/budget-review-done, under XDG_STATE_HOME when it is set."""
    base = os.environ.get('XDG_STATE_HOME') or os.path.expanduser('~/.local/state')
    return os.path.join(base, 'russetleaf', DONE_FILE)


def read_done(path=None):
    """The last month recorded as reviewed (YYYY-MM), or None when the file is missing or unreadable."""
    try:
        with open(path or done_path(), encoding='utf-8') as f:
            text = f.read().strip()
    except (OSError, ValueError):
        return None
    return text or None


def due_on(day, done=None):
    """The label of the month whose budget review is due on `day`, or None.

    Due on and after the month's first working day until the done file holds that month. `done`
    is the recorded month (YYYY-MM); None reads the file. A month whose review was never
    recorded stops being due when the next month starts, before that month's first working day.
    """
    if day < first_working_day(day.year, day.month):
        return None
    recorded = read_done() if done is None else done
    return None if recorded == month_key(day) else month_label(day)


def review_due(now=None, done=None):
    """due_on() for the day in New York at Unix time `now` (default: now)."""
    return due_on(today(now), done)


def notify_today(day, done=None):
    """Whether the reminder shows on `day`: a working day from the month's first working day
    through day 7, while the month's review is not recorded, so a run missed on the first working
    day (the workstation off at 08:00) still notifies on the next weekday the timer fires."""
    return day.day <= 7 and is_working_day(day) and due_on(day, done) is not None


def record_done(day, path=None):
    """Write the month of `day` (YYYY-MM) to the done file."""
    path = path or done_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(month_key(day) + '\n')


def parse_args(argv):
    """(day, record): the --date value (default today in New York) and whether --record-done was given."""
    day, record, args = None, False, list(argv)
    while args:
        arg = args.pop(0)
        if arg == '--record-done':
            record = True
        elif arg == '--date' and args:
            day = date.fromisoformat(args.pop(0))
        else:
            raise ValueError(f'unknown argument: {arg}')
    return day or today(), record


def run(argv):
    try:
        day, record = parse_args(argv)
    except ValueError as error:
        print(f'rl-first-working-day: {error}', file=sys.stderr)
        return 2
    if record:
        record_done(day)
        print(f'budget review recorded as done for {month_label(day)}')
        return 0
    return 0 if notify_today(day) else 1


def main(argv=None):
    """run(), with an unexpected error exiting 255, which systemd counts as a failed
    ExecCondition= (the unit fails) rather than a skipped run (exit 1 to 254)."""
    try:
        return run(sys.argv[1:] if argv is None else argv)
    except Exception as error:  # noqa: BLE001 - any error must mark the unit failed
        print(f'rl-first-working-day: unexpected error: {error}', file=sys.stderr)
        return 255


if __name__ == '__main__':
    sys.exit(main())
