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

Each run covers whole days, so no state is kept between runs: the daily workflow
(.github/workflows/advisory-feed.yml) reports the day before, and run by hand it reports
the last seven days (--days 7), which covers a missed run, posting one message per day.

Usage:
  tools/advisory_feed.py --dry-run                   # print yesterday's message
  tools/advisory_feed.py --date 2026-11-26 --dry-run
  tools/advisory_feed.py --days 7 --dry-run          # the seven days up to yesterday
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
    parser.add_argument('--dry-run', action='store_true',
                        help='print the message instead of posting it')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not 1 <= args.days <= 31:
        print('--days must be from 1 to 31', file=sys.stderr)
        return 2
    last = args.date or (dt.datetime.now(dt.UTC).date() - dt.timedelta(days=1))
    days = [last - dt.timedelta(days=n) for n in range(args.days - 1, -1, -1)]
    webhook_url = os.environ.get('SLACK_WEBHOOK_URL')
    if not args.dry_run and not webhook_url:
        print('SLACK_WEBHOOK_URL is not set', file=sys.stderr)
        return 1
    token = os.environ.get('GITHUB_TOKEN')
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
