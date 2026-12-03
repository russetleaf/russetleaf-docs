#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for advisory_feed.py, with fake API responses: nothing is fetched or posted."""
import contextlib
import datetime as dt
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import advisory_feed as af

DAY = dt.date(2026, 11, 26)


def advisory(ghsa, published, severity='high', cve=None, summary='A flaw'):
    return {'ghsa_id': ghsa, 'cve_id': cve, 'severity': severity, 'published_at': published,
            'summary': summary, 'html_url': f'https://github.com/o/r/security/advisories/{ghsa}'}


def pages(*batches):
    """A fake fetch that returns one batch per page and records the URLs asked for."""
    asked = []

    def fetch(url):
        asked.append(url)
        page = int(url.rsplit('page=', 1)[1])
        return batches[page - 1] if page <= len(batches) else []
    return fetch, asked


class AdvisoriesOn(unittest.TestCase):
    def test_only_the_day_is_kept_oldest_first(self):
        fetch, _ = pages([
            advisory('GHSA-late', '2026-11-27T00:00:00Z'),
            advisory('GHSA-b', '2026-11-26T23:59:59Z'),
            advisory('GHSA-a', '2026-11-26T00:00:00Z'),
            advisory('GHSA-before', '2026-11-25T23:59:59Z'),
        ])
        found = af.advisories_on('o/r', DAY, fetch)
        self.assertEqual([a['ghsa_id'] for a in found], ['GHSA-a', 'GHSA-b'])

    def test_asks_for_published_advisories_newest_first(self):
        fetch, asked = pages([])
        af.advisories_on('o/r', DAY, fetch)
        self.assertIn('/repos/o/r/security-advisories?state=published&sort=published&direction=desc', asked[0])

    def test_pages_until_an_older_advisory(self):
        full = [advisory(f'GHSA-n{i}', '2026-11-28T00:00:00Z') for i in range(af.PAGE_SIZE)]
        fetch, asked = pages(full, [advisory('GHSA-x', '2026-11-26T12:00:00Z'),
                                    advisory('GHSA-old', '2026-11-01T00:00:00Z')],
                             [advisory('GHSA-never', '2026-10-01T00:00:00Z')])
        found = af.advisories_on('o/r', DAY, fetch)
        self.assertEqual([a['ghsa_id'] for a in found], ['GHSA-x'])
        self.assertEqual(len(asked), 2)


class KevOn(unittest.TestCase):
    def test_only_the_day_is_kept_by_cve(self):
        catalog = {'vulnerabilities': [
            {'cveID': 'CVE-2026-2', 'dateAdded': '2026-11-26'},
            {'cveID': 'CVE-2026-9', 'dateAdded': '2026-11-25'},
            {'cveID': 'CVE-2026-1', 'dateAdded': '2026-11-26'},
        ]}
        self.assertEqual([v['cveID'] for v in af.kev_on(catalog, DAY)], ['CVE-2026-1', 'CVE-2026-2'])


class CatchUp(unittest.TestCase):
    def test_posted_through_is_the_day_before_the_last_successful_run(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return {'workflow_runs': [{'run_started_at': '2026-11-27T00:30:00Z'}]}
        self.assertEqual(af.posted_through('o/r', fetch), DAY)
        self.assertIn('/repos/o/r/actions/workflows/advisory-feed.yml/runs?status=success&branch=main', asked[0])

    def test_posted_through_is_none_without_a_successful_run(self):
        self.assertIsNone(af.posted_through('o/r', lambda url: {'total_count': 0, 'workflow_runs': []}))

    def test_days_after_the_last_posted_one(self):
        self.assertEqual(af.catch_up_days(DAY, DAY - dt.timedelta(days=3)),
                         [DAY - dt.timedelta(days=2), DAY - dt.timedelta(days=1), DAY])

    def test_nothing_when_already_posted(self):
        self.assertEqual(af.catch_up_days(DAY, DAY), [])

    def test_only_yesterday_without_a_successful_run(self):
        self.assertEqual(af.catch_up_days(DAY, None), [DAY])

    def test_at_most_seven_days(self):
        days = af.catch_up_days(DAY, DAY - dt.timedelta(days=30))
        self.assertEqual(len(days), af.CATCH_UP_DAYS)
        self.assertEqual(days[-1], DAY)


class FormatMessage(unittest.TestCase):
    def test_nothing_to_report(self):
        self.assertIsNone(af.format_message(DAY, {'o/r': []}, []))

    def test_advisory_line_links_the_cve_or_ghsa_and_escapes(self):
        text = af.format_message(DAY, {'o/r': [
            advisory('GHSA-a', '2026-11-26T01:00:00Z', cve='CVE-2026-5', summary='a <b> & c'),
            advisory('GHSA-b', '2026-11-26T02:00:00Z', severity=None),
        ]}, [])
        self.assertIn('*o/r* (high): <https://github.com/o/r/security/advisories/GHSA-a|CVE-2026-5> a &lt;b&gt; &amp; c', text)
        self.assertIn('(unknown): <https://github.com/o/r/security/advisories/GHSA-b|GHSA-b>', text)
        self.assertNotIn('KEV catalog', text)

    def test_kev_line_with_ransomware_and_due_date(self):
        text = af.format_message(DAY, {}, [{
            'cveID': 'CVE-2026-1', 'vendorProject': 'Acme', 'product': 'Widget',
            'vulnerabilityName': 'Widget RCE', 'dueDate': '2026-12-17',
            'knownRansomwareCampaignUse': 'Known'}])
        self.assertIn('*KEV:* CVE-2026-1, Acme Widget: Widget RCE (used in ransomware); CISA\'s due date 2026-12-17', text)
        self.assertTrue(text.startswith('*Security advisories for 2026-11-26* (UTC).'))
        self.assertTrue(text.endswith('|cisa.gov>'))


class Main(unittest.TestCase):
    def test_bad_date_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            af.parse_args(['--date', '26/11/2026'])

    def test_days_out_of_range_exit_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(af.main(['--days', '0', '--dry-run']), 2)

    def test_posting_needs_the_webhook(self):
        with mock.patch.dict('os.environ', {}, clear=True), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(af.main(['--date', '2026-11-26']), 1)

    def test_catch_up_needs_the_repository(self):
        with mock.patch.dict('os.environ', {}, clear=True), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(af.main(['--catch-up', '--dry-run']), 1)

    def test_catch_up_posts_only_the_missed_days(self):
        catalog = {'vulnerabilities': [{'cveID': f'CVE-2026-{d}', 'dateAdded': f'2026-11-{d}'}
                                       for d in (24, 25, 26)]}

        def fake_fetch(url, token=None):
            if url == af.KEV_URL:
                return catalog
            if '/actions/workflows/' in url:
                return {'workflow_runs': [{'run_started_at': '2026-11-25T12:23:00Z'}]}
            return []
        env = {'SLACK_WEBHOOK_URL': 'https://hooks.example/x', 'GITHUB_REPOSITORY': 'o/r'}
        with mock.patch.dict('os.environ', env, clear=True), \
                mock.patch.object(af, 'fetch_json', fake_fetch), mock.patch.object(af, 'post') as post, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(af.main(['--date', '2026-11-26', '--catch-up']), 0)
        self.assertEqual([c.args[1].split('*')[1] for c in post.call_args_list],
                         ['Security advisories for 2026-11-25', 'Security advisories for 2026-11-26'])

    def test_each_day_with_news_is_posted_once(self):
        catalog = {'vulnerabilities': [{'cveID': 'CVE-2026-1', 'dateAdded': '2026-11-25'}]}

        def fake_fetch(url, token=None):
            return catalog if url == af.KEV_URL else []
        with mock.patch.dict('os.environ', {'SLACK_WEBHOOK_URL': 'https://hooks.example/x'}, clear=True), \
                mock.patch.object(af, 'fetch_json', fake_fetch), mock.patch.object(af, 'post') as post, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(af.main(['--date', '2026-11-26', '--days', '3']), 0)
        self.assertEqual(post.call_count, 1)
        self.assertIn('2026-11-25', post.call_args.args[1])


if __name__ == '__main__':
    unittest.main()
