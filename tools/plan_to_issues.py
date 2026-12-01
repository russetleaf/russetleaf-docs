#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Create GitHub milestones, labels and one issue per step from a phase's plan and roadmap.

Reads a phase's `plan.md` (steps, tiers, estimates, tests) and `roadmap.md`
(milestones and the steps in each), then creates, in the given repo:
  - one milestone per roadmap milestone, due on its "Latest" date
  - labels: phase, tier and stage
  - one issue per step, with the step's work as a checklist and its test as
    acceptance criteria, in the right milestone
  - with --project, on that organization Projects board: the fields Estimate
    (text), Actual hours (number), Start date and Target date (dates); every
    step's issue, with its estimate and its milestone's start and latest dates

It is a dry run unless --apply is given, and it is safe to run again: milestones,
labels and issues that already exist (matched by title or name) are not created
again; an existing milestone's due date and description, and the estimate line at
the top of an existing issue, are updated when the plan or roadmap changed them
(nothing else in an issue is touched); board values that already match are not
written again. Needs the GitHub CLI
(`gh`), signed in with access to the repo, and with the `project` scope for --project.

Usage:
  tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs
  tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --apply
  tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project 1 --apply
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
from pathlib import Path

TIER_COLOURS = {'Core': '0e8a16', 'Extended': '1d76db', 'Advanced': '5319e7'}


def slug(heading):
    h = re.sub(r'[^\w\- ]', '', heading.strip().lower())
    return h.replace(' ', '-')


def parse_plan(text):
    """Return steps in plan order: number, title, anchor, do, test, tier, estimate."""
    steps = []
    for m in re.finditer(r'^### (Step (\d+\.\d+[a-z]?)(?: \(optional\))?: (.+))$', text, re.M):
        start = m.end()
        nxt = re.search(r'^#{2,3} ', text[start:], re.M)
        body = text[start:start + nxt.start()] if nxt else text[start:]
        do = re.search(r'\*\*Do(?:[^*]*)?:?\*\*:?(.*?)(?=^\*\*Test:\*\*|\Z)', body, re.S | re.M)
        test = re.search(r'^\*\*Test:\*\*(.*)', body, re.S | re.M)
        steps.append({'num': m.group(2), 'title': m.group(3).strip(), 'anchor': slug(m.group(1)),
                      'do': do.group(1).strip() if do else body.strip(),
                      'test': test.group(1).strip() if test else ''})
    checklist = text.split('## Progress checklist', 1)[1] if '## Progress checklist' in text else ''
    rows = {m.group(1): (m.group(2), m.group(3)) for m in
            re.finditer(r'^\| (\d+\.\d+[a-z]?) [^|]*\| (\w+) \| (\d+–\d+) \|', checklist, re.M)}
    for s in steps:
        s['tier'], s['estimate'] = rows.get(s['num'], ('Unknown', '?'))
    return steps


def expand(spec, order):
    """'0.1–1.1, 5.10' -> the steps in plan order covered by each item."""
    out = []
    for part in [p.strip() for p in spec.split(',') if p.strip()]:
        if '–' in part:
            a, b = [x.strip() for x in part.split('–')]
            out += order[order.index(a):order.index(b) + 1]
        else:
            out.append(part)
    return out


def parse_roadmap(text, order):
    milestones = []
    for line in text.splitlines():
        m = re.match(r'^\| \*\*(M\d+ [^*]+)\*\* \| ([^|]+) \| [^|]+ \| ([^|]+) \| ([^|]+) \| ([^|]+) \|', line)
        if m:
            start, latest = (dt.datetime.strptime(m.group(g).strip(), '%a, %b %d, %Y').date() for g in (3, 5))
            milestones.append({'title': m.group(1).strip(), 'steps': expand(m.group(2), order),
                               'start': start, 'target': m.group(4).strip(), 'due': latest})
    return milestones


def checklist(text, prefix='- [ ] '):
    bullets = re.findall(r'^- (.+)$', text, re.M)
    if bullets:
        return '\n'.join(prefix + b for b in bullets)
    return prefix + 'Complete the work described above.'


def issue_body(step, phase_name, plan_url):
    criteria = [c.strip().rstrip('.') for c in re.split(r';\s+', step['test']) if c.strip()]
    lines = [
        f"**{phase_name}, step {step['num']}** · tier: **{step['tier']}** · estimate: **{step['estimate']} h**",
        f"Plan: {plan_url}#{step['anchor']}" if plan_url else '',
        '', '## Work', '', '\n'.join(l for l in step['do'].splitlines() if not l.startswith('- ')).strip(), '', '## Tasks', '',
        checklist(step['do']),
        '- [ ] Write the step spec from `docs/specs/TEMPLATE.md` before starting',
        '- [ ] Record actual hours (and node memory, where relevant) in the plan\'s checklist',
        '', '## Acceptance criteria (the step\'s test)', '',
        '\n'.join(f'- [ ] {c}' for c in criteria) or '- [ ] See the plan',
    ]
    return '\n'.join(lines).strip() + '\n'


def gh(args, apply, stdin=None):
    if not apply:
        print('  would run: gh ' + ' '.join(a if ' ' not in a else repr(a) for a in args[:6]) + (' ...' if len(args) > 6 else ''))
        return ''
    res = subprocess.run(['gh'] + args, input=stdin, text=True, capture_output=True)
    if res.returncode != 0:
        sys.exit(f'gh failed: {res.stderr.strip()}')
    return res.stdout


def create_issue(args, stdin, title, repo):
    """Create one issue, pausing after it, and retrying a failure only if the issue does not exist.

    GitHub limits how fast content is created and asks for at least a second between
    requests that create content; going faster gets "Something went wrong" errors, and
    the issue is sometimes created anyway, so the title is checked before each retry.
    """
    for wait in (10, 30, 60, None):
        res = subprocess.run(['gh'] + args, input=stdin, text=True, capture_output=True)
        time.sleep(1)
        if res.returncode == 0:
            return
        if wait is None:
            sys.exit(f'gh failed: {res.stderr.strip()}')
        print(f'  failed ({res.stderr.strip()[:80]}); checking and retrying in {wait} s: {title}')
        time.sleep(wait)
        found = gh(['issue', 'list', '--repo', repo, '--state', 'all', '--search', f'"{title}" in:title',
                    '--json', 'title'], True)
        if title in {i['title'] for i in json.loads(found)}:
            return


PROJECT_FIELDS = {'Estimate': 'TEXT', 'Actual hours': 'NUMBER', 'Start date': 'DATE', 'Target date': 'DATE'}


def gh_write(args):
    """Run a gh command that changes the board: pause after it, and retry it after a failure.

    Adding an item that is already on the board and setting a field to a value are both
    safe to repeat, so a failed request (often GitHub's limit on fast writes) is simply retried.
    """
    for wait in (10, 30, 60, None):
        res = subprocess.run(['gh'] + args, text=True, capture_output=True, check=False)
        time.sleep(1)
        if res.returncode == 0:
            return res.stdout
        if wait is None:
            sys.exit(f'gh failed: {res.stderr.strip()}')
        print(f'  failed ({res.stderr.strip()[:80]}); retrying in {wait} s')
        time.sleep(wait)


def fill_project(a, steps, by_step, milestones, phase_num):
    """Put every step's issue on the --project board with its estimate and its milestone's dates."""
    owner = a.repo.split('/')[0]
    proj = ['--owner', owner, '--format', 'json']
    if not a.apply:
        print(f"  would add {len(steps)} issues to {owner}'s project {a.project}, creating any missing fields "
              f"({', '.join(PROJECT_FIELDS)}), and set Estimate, Start date and Target date")
        return
    project_id = json.loads(gh(['project', 'view', str(a.project)] + proj, True))['id']
    fields = {f['name']: f['id'] for f in json.loads(gh(['project', 'field-list', str(a.project)] + proj, True))['fields']}
    for name, kind in PROJECT_FIELDS.items():
        if name not in fields:
            fields[name] = json.loads(gh_write(['project', 'field-create', str(a.project), '--name', name,
                                                '--data-type', kind] + proj))['id']
            print(f'  field created: {name}')
    items = {i['content']['number']: i for i in json.loads(gh(['project', 'item-list', str(a.project), '--limit', '1000']
                                                              + proj, True))['items'] if i.get('content', {}).get('number')}
    issues = {i['title']: i for i in json.loads(gh(['issue', 'list', '--repo', a.repo, '--state', 'all', '--limit', '1000',
                                                    '--json', 'number,title,url'], True))}
    by_title = {m['title']: m for m in milestones}
    for s in steps:
        issue = issues.get(f"[P{phase_num}] {s['num']} {s['title']}")
        if not issue:
            sys.exit(f"no issue for step {s['num']}: run without --project first")
        item = items.get(issue['number'])
        item_id = item['id'] if item else json.loads(gh_write(['project', 'item-add', str(a.project), '--url', issue['url']]
                                                             + proj))['id']
        m = by_title[by_step[s['num']]]
        for name, flag, value in (('Estimate', '--text', f"{s['estimate']} h"),
                                  ('Start date', '--date', m['start'].isoformat()),
                                  ('Target date', '--date', m['due'].isoformat())):
            if item and item.get(name.lower()) == value:
                continue
            gh_write(['project', 'item-edit', '--id', item_id, '--project-id', project_id,
                      '--field-id', fields[name], flag, value])
        print(f"  on the board: #{issue['number']} {s['num']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--phase-dir', required=True, help='e.g. docs/phase-1-russetleaf-dev')
    ap.add_argument('--repo', required=True, help='owner/name of the GitHub repo')
    ap.add_argument('--branch', default='main')
    ap.add_argument('--apply', action='store_true', help='actually create things (default: dry run)')
    ap.add_argument('--project', type=int, help="number of the repo owner's Projects board to fill (see the usage notes)")
    a = ap.parse_args()

    phase_dir = Path(a.phase_dir)
    phase_num = re.search(r'phase-(\d)', phase_dir.name).group(1)
    phase_name = f'Phase {phase_num}'
    steps = parse_plan((phase_dir / 'plan.md').read_text())
    order = [s['num'] for s in steps]
    roadmap = phase_dir / 'roadmap.md'
    if not roadmap.exists():
        sys.exit(f'{roadmap} not found: write the phase roadmap (milestones and their steps) first')
    milestones = parse_roadmap(roadmap.read_text(), order)
    by_step = {s: m['title'] for m in milestones for s in m['steps']}
    missing = [s for s in order if s not in by_step]
    if missing:
        sys.exit(f'steps not in any roadmap milestone: {missing}')
    plan_url = f'https://github.com/{a.repo}/blob/{a.branch}/{phase_dir.as_posix()}/plan.md'
    print(f"{'Applying' if a.apply else 'Dry run'}: {len(milestones)} milestones, {len(steps)} issues for {a.repo}")

    existing_ms, existing_issues = {}, {}
    if a.apply:
        existing_ms = {m['title']: m for m in json.loads(gh(['api', f'repos/{a.repo}/milestones?state=all&per_page=100'], True))}
        existing_issues = {i['title']: i for i in json.loads(gh(['issue', 'list', '--repo', a.repo, '--state', 'all', '--limit', '1000',
                                                                 '--json', 'title,number,body'], True))}
        existing_labels = {lb['name'] for lb in json.loads(gh(['label', 'list', '--repo', a.repo, '--limit', '1000', '--json', 'name'], True))}

    labels = [(f'phase-{phase_num}', 'fbca04', phase_name)]
    labels += [(f'tier:{t.lower()}', c, f'{t} tier') for t, c in TIER_COLOURS.items()]
    labels += [(f'stage:{n}', 'ededed', f'Stage {n}') for n in sorted({s.split('.')[0] for s in order}, key=int)]
    for name, color, desc in labels:
        if a.apply and name in existing_labels:
            continue
        gh(['label', 'create', name, '--repo', a.repo, '--color', color, '--description', desc], a.apply)
        if a.apply:
            time.sleep(1)

    for m in milestones:
        description = f"{phase_name}. Target {m['target']}; latest {m['due']:%a, %b %-d, %Y}. Steps: {', '.join(m['steps'])}."
        old = existing_ms.get(m['title'])
        if old:
            if (old.get('due_on') or '')[:10] == m['due'].isoformat() and old.get('description') == description:
                print(f"  milestone exists: {m['title']}")
                continue
            print(f"  milestone updated: {m['title']}")
            gh_write(['api', '-X', 'PATCH', f"repos/{a.repo}/milestones/{old['number']}",
                      '-f', f"due_on={m['due'].isoformat()}T23:59:59Z", '-f', f'description={description}'])
            continue
        if a.apply:
            time.sleep(1)
        gh(['api', f'repos/{a.repo}/milestones', '-f', f"title={m['title']}",
            '-f', f"due_on={m['due'].isoformat()}T23:59:59Z", '-f', f'description={description}'], a.apply)

    for s in steps:
        title = f"[P{phase_num}] {s['num']} {s['title']}"
        if title in existing_issues:
            old = existing_issues[title]
            first, _, rest = old['body'].partition('\n')
            want = issue_body(s, phase_name, plan_url).partition('\n')[0]
            if first != want:
                print(f'  issue estimate updated: {title}')
                gh_write(['issue', 'edit', str(old['number']), '--repo', a.repo, '--body', f'{want}\n{rest}'])
            else:
                print(f'  issue exists: {title}')
            continue
        args = ['issue', 'create', '--repo', a.repo, '--title', title, '--body-file', '-',
                '--milestone', by_step[s['num']], '--label', f'phase-{phase_num}',
                '--label', f"tier:{s['tier'].lower()}", '--label', f"stage:{s['num'].split('.')[0]}"]
        if a.apply:
            create_issue(args, issue_body(s, phase_name, plan_url), title, a.repo)
        else:
            gh(args, False)
    if a.project:
        fill_project(a, steps, by_step, milestones, phase_num)
    if not a.apply:
        sys.stdout.reconfigure(errors='replace')
        print('\nExample issue body:\n' + '-' * 60 + '\n' + issue_body(steps[min(7, len(steps) - 1)], phase_name, plan_url))


if __name__ == '__main__':
    main()
