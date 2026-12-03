#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Post one day's security advisories to Slack's #rl-security.

Reads, for one UTC calendar day (yesterday by default):
  - the GitHub security advisories published that day for Talos, Cilium and Argo CD, which
    publish their advisories only there (GitHub's REST API, repository advisories)
  - the vulnerabilities added that day to CISA's Known Exploited Vulnerabilities catalog
    (its JSON file)
and posts them as one message through a Slack incoming webhook, or posts nothing when there
are none. Kubernetes and WordPress reach the channel through Slack's RSS app instead
(security policy, docs/security/policy.md).

Each run covers whole days and posts one message per day. On its hourly schedule the
workflow (.github/workflows/advisory-feed.yml) runs with --catch-up: it asks GitHub's API for
the workflow's last successful run, which posted every day up to the day before it started,
and posts the days since then up to yesterday, at most seven, or nothing when they are already
posted. GitHub starts scheduled runs late or drops them under load, so a dropped run is made up
by the next one, and no state is kept outside GitHub. Run by hand, the workflow posts the last
seven days again (--days 7).

Usage:
  tools/advisory_feed.py --dry-run                   # print yesterday's message
  tools/advisory_feed.py --date 2026-11-26 --dry-run
  tools/advisory_feed.py --days 7 --dry-run          # the seven days up to yesterday
  GITHUB_REPOSITORY=russetleaf/russetleaf-docs tools/advisory_feed.py --catch-up --dry-run
  SLACK_WEBHOOK_URL=... GITHUB_TOKEN=... tools/advisory_feed.py
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.request

GITHUB_REPOS = ('argoproj/argo-cd', 'cilium/cilium', 'siderolabs/talos')
GITHUB_API = 'https://api.github.com'
KEV_URL = 'https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json'
KEV_PAGE = 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog'
USER_AGENT = 'russetleaf-advisory-feed'
PAGE_SIZE = 30  # the API's default page size
MAX_PAGES = 10
WORKFLOW = 'advisory-feed.yml'
CATCH_UP_DAYS = 7


def fetch_json(url, token=None):
    """GET a URL and return its JSON body."""
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def parse_time(value):
    """An ISO 8601 time from GitHub's API, as an aware datetime."""
    return dt.datetime.fromisoformat(value)


def advisories_on(repo, day, fetch):
    """The repo's advisories published on the UTC day, oldest first.

    Pages through the advisories newest-published first, and stops at the first one
    published before the day.
    """
    start = dt.datetime.combine(day, dt.time(), dt.UTC)
    end = start + dt.timedelta(days=1)
    found = []
    for page in range(1, MAX_PAGES + 1):
        batch = fetch(f'{GITHUB_API}/repos/{repo}/security-advisories?state=published'
                      f'&sort=published&direction=desc&per_page={PAGE_SIZE}&page={page}')
        for advisory in batch:
            published = parse_time(advisory['published_at'])
            if published < start:
                return sorted(found, key=lambda a: a['published_at'])
            if published < end:
                found.append(advisory)
        if len(batch) < PAGE_SIZE:
            break
    return sorted(found, key=lambda a: a['published_at'])


def kev_on(catalog, day):
    """The catalog's vulnerabilities added on the day, by CVE ID."""
    added = [v for v in catalog['vulnerabilities'] if v.get('dateAdded') == day.isoformat()]
    return sorted(added, key=lambda v: v['cveID'])


def posted_through(repo, fetch):
    """The last day posted: the day before the workflow's last successful run started.

    None when the workflow has never succeeded on main.
    """
    found = fetch(f'{GITHUB_API}/repos/{repo}/actions/workflows/{WORKFLOW}/runs'
                  f'?status=success&branch=main&per_page=1')
    runs = found.get('workflow_runs') or []
    if not runs:
        return None
    started = parse_time(runs[0]['run_started_at']).astimezone(dt.UTC)
    return started.date() - dt.timedelta(days=1)


def catch_up_days(last, through):
    """The days after `through` up to `last`, at most CATCH_UP_DAYS; [last] when none was posted."""
    if through is None:
        return [last]
    first = max(through + dt.timedelta(days=1), last - dt.timedelta(days=CATCH_UP_DAYS - 1))
    return [first + dt.timedelta(days=n) for n in range((last - first).days + 1)]


def escape(text):
    """Escape Slack's control characters (&, < and >) in plain text."""
    return (text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def format_message(day, by_repo, kev):
    """The Slack message (mrkdwn), or None when there is nothing to report."""
    lines = []
    for repo, advisories in by_repo.items():
        for a in advisories:
            ident = a.get('cve_id') or a['ghsa_id']
            severity = a.get('severity') or 'unknown'
            lines.append(f"• *{escape(repo)}* ({escape(severity)}): <{a['html_url']}|{escape(ident)}> "
                         f"{escape(a.get('summary'))}")
    for v in kev:
        ransomware = ' (used in ransomware)' if v.get('knownRansomwareCampaignUse') == 'Known' else ''
        lines.append(f"• *KEV:* {escape(v['cveID'])}, {escape(v.get('vendorProject'))} "
                     f"{escape(v.get('product'))}: {escape(v.get('vulnerabilityName'))}{ransomware}; "
                     f"CISA's due date {escape(v.get('dueDate'))}")
    if not lines:
        return None
    header = (f"*Security advisories for {day.isoformat()}* (UTC). Each one that affects a "
              f"component in use gets an issue with its severity and deadline (ADR 1011).")
    footer = f"KEV catalog: <{KEV_PAGE}|cisa.gov>"
    return '\n'.join([header, *lines, footer] if kev else [header, *lines])


def post(webhook_url, text):
    """Post the text through the incoming webhook; Slack answers `ok`."""
    body = json.dumps({'text': text}).encode()
    request = urllib.request.Request(webhook_url, data=body, method='POST',
                                     headers={'Content-type': 'application/json',
                                              'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        answer = response.read().decode()
    if answer != 'ok':
        raise RuntimeError(f'Slack answered {answer!r}')


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--date', type=dt.date.fromisoformat,
                        help='the UTC day to report, YYYY-MM-DD (default: yesterday)')
    parser.add_argument('--days', type=int, default=1,
                        help='how many days to report, ending with --date (default: 1)')
    parser.add_argument('--catch-up', action='store_true',
                        help='report the days since the last successful run of the workflow, '
                             f'at most {CATCH_UP_DAYS} (needs GITHUB_REPOSITORY)')
    parser.add_argument('--dry-run', action='store_true',
                        help='print the message instead of posting it')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not 1 <= args.days <= 31:
        print('--days must be from 1 to 31', file=sys.stderr)
        return 2
    last = args.date or (dt.datetime.now(dt.UTC).date() - dt.timedelta(days=1))
    webhook_url = os.environ.get('SLACK_WEBHOOK_URL')
    if not args.dry_run and not webhook_url:
        print('SLACK_WEBHOOK_URL is not set', file=sys.stderr)
        return 1
    token = os.environ.get('GITHUB_TOKEN')
    if args.catch_up:
        repo = os.environ.get('GITHUB_REPOSITORY')
        if not repo:
            print('--catch-up needs GITHUB_REPOSITORY (owner/repo)', file=sys.stderr)
            return 1
        through = posted_through(repo, lambda url: fetch_json(url, token))
        days = catch_up_days(last, through)
        if not days:
            print(f'Already posted through {through.isoformat()}.')
            return 0
        if through is not None and days[0] > through + dt.timedelta(days=1):
            print(f'Only the last {CATCH_UP_DAYS} days are posted; the days after '
                  f'{through.isoformat()} and before {days[0].isoformat()} are skipped.',
                  file=sys.stderr)
    else:
        days = [last - dt.timedelta(days=n) for n in range(args.days - 1, -1, -1)]
    catalog = fetch_json(KEV_URL)
    for day in days:
        by_repo = {repo: advisories_on(repo, day, lambda url: fetch_json(url, token)) for repo in GITHUB_REPOS}
        message = format_message(day, by_repo, kev_on(catalog, day))
        if message is None:
            print(f'Nothing to report for {day.isoformat()}.')
        elif args.dry_run:
            print(message)
        else:
            post(webhook_url, message)
            print(f'Posted the advisories for {day.isoformat()}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
