#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""The weekly progress review: hours, progress and a forecast for each roadmap milestone.

Reads Timewarrior's intervals (`timew export`; each tagged with the plan step it was spent
on, or `pm`), the phase's plan and roadmap, and which step issues are closed, then prints:
  - the hours tracked in the last seven days, per step
  - each step's actual hours so far, and the performance factor: actual hours of the measured
    steps divided by the midpoints of their estimates. A step is measured when it is finished
    and its first tracked hour is on or after the roadmap's baseline date, so its estimate was
    set before work on it began; the factor stays 1.0 until three steps are measured, since one
    or two steps say little about the estimates (decision log, 2026-12-07)
  - each milestone's forecast finish: its unfinished steps' estimate midpoints, times the
    performance factor, at the pace of the last four weeks (or the roadmap's planned pace,
    until four weeks of tracking exist), compared with its target and latest dates
  - the status: on track (every forecast by its target date), at risk (a forecast after a
    target date) or off track (a forecast after a latest date, which calls for re-baselining
    the roadmap that week)
  - the open lead times: each row of the roadmap's "Lead times" table whose status does not
    start with "Done", with the date it is ready (its start step's forecast finish, or the date
    it was requested, plus its lead time) against the forecast start of the step that needs it,
    recalculated from this week's forecast, so a faster pace or a re-estimate that leaves too
    little time shows at once; a lead time that no longer fits makes the status at least at
    risk (decision log, 2026-12-08)
  - the security deadline issues in the code repo (--code-repo, russetleaf-wordpress by default):
    each open issue labeled `deadline:<severity>` (step 5.1's tools/deadline_issues.py), with its
    due date and whether it is past due (ADR 1011); and the `deadline:unrated` issues closed in
    the last 90 days whose "Actual severity on review" is medium or low: two or more meet the
    trigger of improvement I1-44, the NVD severity lookup (decision log, 2026-12-27)

With --apply it also sets each step's Actual hours on the --project board, and posts the
status, with the report, as the board's status update. It is a dry run otherwise.
Needs the GitHub CLI (`gh`) with the `project` scope, and Timewarrior.

Usage:
  tools/progress_report.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project 1
  tools/progress_report.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project 1 --apply
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_to_issues import gh, gh_write, parse_plan, parse_roadmap

WORKDAYS_PER_WEEK = 6  # Saturdays off


def midpoint(estimate):
    low, high = (float(x) for x in estimate.split('–'))
    return (low + high) / 2


def utc(stamp):
    """A Timewarrior timestamp (20261201T180434Z) as a UTC datetime."""
    return dt.datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.UTC)


def tracked_intervals():
    """Timewarrior's closed and open intervals as (start, end, tags), in UTC."""
    res = subprocess.run(['timew', 'export'], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        sys.exit(f'timew export failed: {res.stderr.strip()}')
    now = dt.datetime.now(dt.UTC)
    return [(utc(i['start']), utc(i['end']) if 'end' in i else now, i.get('tags', []))
            for i in json.loads(res.stdout or '[]')]


def hours_by_tag(intervals, since=None):
    totals = {}
    for start, end, tags in intervals:
        if since and end <= since:
            continue
        start = max(start, since) if since else start
        for tag in tags:
            totals[tag] = totals.get(tag, 0.0) + (end - start).total_seconds() / 3600
    return totals


def all_in_factor(hours_since, earned, measured, min_measured=3):
    """The performance factor (decision log, 2026-12-28): every hour tracked under a step or `pm`
    since the baseline, over the estimate midpoints of the measured steps (the hours earned), so
    `pm`, rework and work on unfinished steps count; 1.0 until `min_measured` steps are measured."""
    if measured < min_measured or not earned or not hours_since:
        return 1.0
    return hours_since / earned


def add_workdays(day, hours, pace):
    """The date on which `hours` more work is done, at `pace` hours a week, Saturdays off."""
    per_day = pace / WORKDAYS_PER_WEEK
    while hours > 0:
        day += dt.timedelta(days=1)
        if day.weekday() != 5:
            hours -= per_day
    return day


def open_lead_times(roadmap):
    """The rows of the roadmap's "Lead times" table that are not done, as
    (item, starts in, needed by, lead time, status)."""
    section = re.search(r'^## Lead times\n(.*?)(?=^## |\Z)', roadmap, re.MULTILINE | re.DOTALL)
    rows = []
    for line in (section.group(1) if section else '').splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) != 5 or cells[0] == 'Item' or set(cells[0]) <= {'-'}:
            continue
        if not cells[4].startswith('Done'):
            rows.append(tuple(cells))
    return rows


def step_of(cell):
    """The step a lead-time cell starts with ("Step 7.1, which ..."), or None."""
    m = re.match(r'\s*Step (\d+\.\d+[a-z]?)\b', cell)
    return m.group(1) if m else None


def lead_days(cell):
    """A lead-time cell's length in whole days, from the number it starts with, or None."""
    m = re.match(r'\s*(\d+) (hour|day|week)s?\b', cell)
    if not m:
        return None
    n = int(m.group(1))
    return {'hour': -(-n // 24), 'day': n, 'week': 7 * n}[m.group(2)]


def check_lead_time(row, dates, done, today):
    """Whether one lead time is ready before the step that needs it, at this week's forecast.

    `dates` maps each unfinished step to its forecast (start, finish). The wait begins when its
    start step finishes, or on the date it was requested ("Requested YYYY-MM-DD" in its status),
    and must end by the forecast start of the step that needs it. Returns (text, late)."""
    _, starts, needed, lead, status = row
    start_step, needed_step, days = step_of(starts), step_of(needed), lead_days(lead)
    if start_step is None or days is None:
        return 'cannot check: "Starts in" must start with a step and "Lead time" with a number of days', True
    if needed_step is None:
        if start_step in done:
            return f'follow-up: {days} days after step {start_step}, which is done', False
        return f'follow-up: {days} days after step {start_step} finishes ({dates[start_step][1]:%a, %b %-d})', False
    if needed_step in done:
        return f'step {needed_step} is done', False
    if needed_step == start_step:
        return f"inside step {needed_step}: allow {days} day{'s' if days != 1 else ''} before its test", False
    requested = re.match(r'Requested (\d{4}-\d{2}-\d{2})', status)
    if requested:
        ready, basis = dt.date.fromisoformat(requested.group(1)) + dt.timedelta(days=days), 'requested'
    elif start_step in done:
        ready, basis = today + dt.timedelta(days=days), f'not started although step {start_step} is done: start it now'
    else:
        ready, basis = dates[start_step][1] + dt.timedelta(days=days), f'after step {start_step}'
    needed_on = max(dates[needed_step][0], today)
    slack = (needed_on - ready).days
    if slack < 0:
        advice = 'follow the request up' if requested else 'start it in an earlier step, or now'
        return (f'**late by {-slack} days**: ready {ready:%a, %b %-d} ({basis}), needed {needed_on:%a, %b %-d} '
                f'by step {needed_step}; {advice}', True)
    return f'ready {ready:%a, %b %-d} ({basis}), needed {needed_on:%a, %b %-d}: {slack} days to spare', False


UNRATED_TRIGGER = 2          # improvement I1-44's trigger (decision log, 2026-12-27)
UNRATED_WINDOW_DAYS = 90
ACTUAL_SEVERITY = re.compile(r'\*\*Actual severity on review:\*\*\s*(critical|high|medium|low)\b', re.IGNORECASE)
DUE_IN_TITLE = re.compile(r'due (\d{4}-\d{2}-\d{2})\]')


def deadline_label(issue):
    """The issue's `deadline:<severity>` label without its prefix, or None."""
    for label in issue.get('labels', []):
        name = label.get('name', '') if isinstance(label, dict) else str(label)
        if name.startswith('deadline:'):
            return name.split(':', 1)[1]
    return None


def deadline_section(issues, today):
    """Report lines for the code repo's deadline issues, and whether I1-44's trigger is met.

    issues: `gh issue list --json number,title,state,labels,closedAt,body` output, open and
    closed. Open ones are listed with their due date (from the title) and whether they are past
    due; closed `deadline:unrated` ones from the last 90 days whose actual severity on review is
    medium or low are counted against the trigger."""
    rows, overrated = [], 0
    since = today - dt.timedelta(days=UNRATED_WINDOW_DAYS)
    for issue in sorted(issues, key=lambda i: i.get('title', '')):
        severity = deadline_label(issue)
        if severity is None:
            continue
        if issue.get('state') == 'OPEN':
            due = DUE_IN_TITLE.search(issue.get('title', ''))
            due_day = dt.date.fromisoformat(due.group(1)) if due else None
            mark = 'past due' if due_day and due_day < today else 'open'
            rows.append(f"| #{issue['number']} | {severity} | {due_day or '?'} | {mark} |")
        elif severity == 'unrated' and (issue.get('closedAt') or '')[:10] >= since.isoformat():
            actual = ACTUAL_SEVERITY.search(issue.get('body') or '')
            if actual and actual.group(1).lower() in ('medium', 'low'):
                overrated += 1
    met = overrated >= UNRATED_TRIGGER
    lines = ['Security deadline issues (ADR 1011), open:', '', '| Issue | Severity | Due | |', '|---|---|---|---|',
             *(rows or ['| (none) | | | |']), '',
             (f'Unrated WPScan findings closed in the last {UNRATED_WINDOW_DAYS} days that were medium or low on '
              f'review: {overrated} (trigger at {UNRATED_TRIGGER}).')]
    if met:
        lines.append('I1-44 trigger met: build the NVD severity lookup.')
    return lines, met


def code_repo_issues(repo):
    """The code repo's deadline issues, open and closed, or None when gh cannot read them."""
    res = subprocess.run(['gh', 'issue', 'list', '--repo', repo, '--state', 'all', '--limit', '1000',
                          '--search', 'label:deadline:critical,deadline:high,deadline:kev,deadline:unrated',
                          '--json', 'number,title,state,labels,closedAt,body'],
                         stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return None
    return json.loads(res.stdout or '[]')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--phase-dir', required=True, help='e.g. docs/phase-1-russetleaf-dev')
    ap.add_argument('--repo', required=True, help='owner/name of the repo with the step issues')
    ap.add_argument('--project', type=int, required=True, help="number of the repo owner's Projects board")
    ap.add_argument('--apply', action='store_true', help='update the board and post the status (default: dry run)')
    ap.add_argument('--code-repo', default='russetleaf/russetleaf-wordpress',
                    help='owner/name of the repo with the security deadline issues')
    a = ap.parse_args()

    phase_dir = Path(a.phase_dir)
    phase_num = re.search(r'phase-(\d)', phase_dir.name).group(1)
    plan_text = (phase_dir / 'plan.md').read_text()
    steps = parse_plan(plan_text)
    # The done date of each step, from the plan's progress checklist
    done_on = dict(re.findall(r'^\| (\d+\.\d+[a-z]?) [^|]*\| \w+ \| [^|]+ \| ☑ \| (\d{4}-\d{2}-\d{2}) \|',
                              plan_text.split('## Progress checklist', 1)[-1], re.MULTILINE))
    roadmap = (phase_dir / 'roadmap.md').read_text()
    milestones = parse_roadmap(roadmap, [s['num'] for s in steps])
    planned_pace = float(re.search(r'about \*\*(\d+) hours a week\*\*', roadmap).group(1))
    baseline = re.search(r'baseline of (\d{4}-\d{2}-\d{2})', roadmap).group(1)
    issues = json.loads(gh(['issue', 'list', '--repo', a.repo, '--state', 'all', '--limit', '1000',
                            '--json', 'number,title,state,closedAt'], True))
    closed = {i['title']: (i['closedAt'] or '')[:10] for i in issues if i['state'] == 'CLOSED'}
    title = {s['num']: f"[P{phase_num}] {s['num']} {s['title']}" for s in steps}
    done = {n for n, t in title.items() if t in closed}
    intervals = tracked_intervals()
    now = dt.datetime.now(dt.UTC)
    first_hour = {}
    for start, _, tags in intervals:
        for tag in tags:
            first_hour[tag] = min(first_hour.get(tag, start), start)
    since = dt.datetime.fromisoformat(baseline).replace(tzinfo=dt.UTC)
    finished = {n for n in done if done_on.get(n, closed[title[n]]) >= baseline}
    measured = {n for n in finished if first_hour.get(n, now) >= since}
    actual = hours_by_tag(intervals)
    week = hours_by_tag(intervals, now - dt.timedelta(days=7))
    four_weeks = hours_by_tag(intervals, now - dt.timedelta(days=28))
    step_nums = {s['num'] for s in steps}
    first = min((start for start, _, tags in intervals if set(tags) & step_nums and 'reconstructed' not in tags),
                default=now)
    tracked_weeks = (now - first).days / 7
    if tracked_weeks >= 4:
        pace = sum(h for t, h in four_weeks.items() if t in step_nums or t == 'pm') / 4
        pace_note = f'the pace of the last four weeks ({pace:.0f} hours a week)'
    else:
        pace, pace_note = planned_pace, f"the roadmap's {planned_pace:.0f} hours a week (under four weeks tracked)"

    done_mid = sum(midpoint(s['estimate']) for s in steps if s['num'] in measured)
    hours_since = sum(h for t, h in hours_by_tag(intervals, since).items() if t in step_nums or t == 'pm')
    min_measured = 3
    factor = all_in_factor(hours_since, done_mid, len(measured), min_measured)

    # Agent use (decision log, 2026-12-01): the performance factor of the finished steps that
    # used the prep agent against those that did not, and the share of hours spent on rework
    with_agents = {t for _, _, tags in intervals if 'agents' in tags for t in tags} & measured

    def group_factor(group):
        mid = sum(midpoint(s['estimate']) for s in steps if s['num'] in group)
        return sum(actual.get(n, 0.0) for n in group) / mid if mid else None

    tracked = [(s, e, tags) for s, e, tags in intervals if 'reconstructed' not in tags]
    all_since = sum(h for t, h in hours_by_tag(tracked, since).items() if t in step_nums or t == 'pm')
    rework = hours_by_tag(tracked, since).get('rework', 0.0)
    fmt = lambda f, n: f'{f:.2f} ({n} steps)' if f is not None else f'none yet ({n} steps)'
    agent_line = (f'Agent use since {baseline}: performance factor with the prep agent '
                  f'{fmt(group_factor(with_agents), len(with_agents))}, without '
                  f'{fmt(group_factor(measured - with_agents), len(measured - with_agents))}; rework '
                  f'{rework:.1f} of {all_since:.1f} hours ({100 * rework / all_since if all_since else 0:.0f}%).')

    today = dt.datetime.now().date()
    lines, status, cursor = [], 'ON_TRACK', today
    by_num = {s['num']: s for s in steps}
    # Each unfinished step's forecast start and finish, in milestone order, for the lead times
    dates, hours_ahead = {}, 0.0
    for m in milestones:
        for n in m['steps']:
            if n in done or n in dates:
                continue
            begin = add_workdays(today, hours_ahead, pace) if hours_ahead else today
            hours_ahead += max(midpoint(by_num[n]['estimate']) * factor - actual.get(n, 0.0), 0.0)
            dates[n] = (begin, add_workdays(today, hours_ahead, pace) if hours_ahead else today)
    for m in milestones:
        remaining = sum(max(midpoint(by_num[n]['estimate']) * factor - actual.get(n, 0.0), 0.0)
                        for n in m['steps'] if n not in done)
        cursor = add_workdays(cursor, remaining, pace) if remaining else cursor
        target = dt.datetime.strptime(m['target'], '%a, %b %d, %Y').date()
        if cursor > m['due']:
            mark, status = 'after its latest date', 'OFF_TRACK'
        elif cursor > target:
            mark = 'after its target date'
            status = 'AT_RISK' if status == 'ON_TRACK' else status
        else:
            mark = 'on time'
        lines.append(f"| {m['title']} | {remaining:.0f} | {cursor:%a, %b %-d, %Y} | {m['target']} | "
                     f"{m['due']:%a, %b %-d, %Y} | {mark} |")

    lead_rows = []
    for row in open_lead_times(roadmap):
        check, late = check_lead_time(row, dates, done, today)
        lead_rows.append(f'| {row[0]} | {row[4]} | {check} |')
        status = 'AT_RISK' if late and status == 'ON_TRACK' else status
    label = {'ON_TRACK': 'On track', 'AT_RISK': 'At risk', 'OFF_TRACK': 'Off track'}[status]
    code_issues = code_repo_issues(a.code_repo)
    if code_issues is None:
        deadline_lines = [f'Security deadline issues: could not read {a.code_repo} with gh.']
    else:
        deadline_lines, _ = deadline_section(code_issues, today)
    week_rows = [f'| {t} | {h:.1f} |' for t, h in sorted(week.items()) if t in step_nums or t == 'pm']
    report = '\n'.join([
        f'**Weekly progress review, {today:%a, %b %-d, %Y}: {label}**', '',
        (f"Hours tracked in the last seven days: **{sum(h for t, h in week.items() if t in step_nums or t == 'pm'):.1f}**"
         f' (planned pace {planned_pace:.0f}). Forecasts use {pace_note} and a performance factor of'
         f' **{factor:.2f}** (every hour tracked under a step or `pm` since the baseline of {baseline}, over the'
         f' estimate midpoints of the steps both started and finished since then: {len(measured)} so far;'
         f' 1.0 until {min_measured}).'),
        '', '| Step | Hours this week |', '|---|---|', *(week_rows or ['| (none) | 0 |']), '',
        '| Milestone | Hours left (forecast) | Forecast finish | Target | Latest | |', '|---|---|---|---|---|---|', *lines,
        '', agent_line,
        '', 'Open lead times (roadmap, "Lead times"), at this week\'s forecast; check each request\'s status too:', '',
        '| Item | Status | Forecast |', '|---|---|---|', *(lead_rows or ['| (none) | | |']),
        '', *deadline_lines,
        *(['', 'Off track calls for re-baselining the roadmap this week (roadmap, "Re-baselining").']
          if status == 'OFF_TRACK' else [])])
    print(report)

    if not a.apply:
        print('\nDry run: nothing changed. With --apply, the board gets each step\'s Actual hours and this status update.')
        return
    owner = a.repo.split('/')[0]
    proj = ['--owner', owner, '--format', 'json']
    project_id = json.loads(gh(['project', 'view', str(a.project)] + proj, True))['id']
    field = next(f['id'] for f in json.loads(gh(['project', 'field-list', str(a.project)] + proj, True))['fields']
                 if f['name'] == 'Actual hours')
    items = json.loads(gh(['project', 'item-list', str(a.project), '--limit', '1000'] + proj, True))['items']
    for item in items:
        num = re.match(rf'\[P{phase_num}\] (\S+) ', item.get('title', ''))
        hours = round(actual.get(num.group(1), 0.0), 1) if num else 0.0
        if hours and item.get('actual hours') != hours:
            gh_write(['project', 'item-edit', '--id', item['id'], '--project-id', project_id,
                      '--field-id', field, '--number', str(hours)])
    start = min(m['start'] for m in milestones)
    query = ('mutation($p:ID!,$s:ProjectV2StatusUpdateStatus!,$b:String!,$sd:Date!,$td:Date!){'
             'createProjectV2StatusUpdate(input:{projectId:$p,status:$s,body:$b,startDate:$sd,targetDate:$td})'
             '{statusUpdate{id}}}')
    gh_write(['api', 'graphql', '-f', f'query={query}', '-f', f'p={project_id}', '-f', f's={status}',
              '-f', f'b={report}', '-f', f'sd={start.isoformat()}', '-f', f'td={cursor.isoformat()}'])
    print(f'\nPosted: {label}; Actual hours updated on the board.')


if __name__ == '__main__':
    main()
