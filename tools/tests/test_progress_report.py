#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for progress_report.py: the lead times (the roadmap table and the weekly date check) and the performance factor.

Nothing is run or posted."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import progress_report as pr

ROADMAP = """# Roadmap

## Lead times

Some text.

| Item | Starts in | Needed by | Lead time | Status |
|---|---|---|---|---|
| A quota | Step 0.1, once it exists | Step 2.0, the accounts | 7 days (assumed) | Requested 2026-12-07 |
| A review | Step 2.3 | Step 5.2 | 96 hours | Not started |
| A finished one | Step 0.1 | Step 1.1 | 3 days | Done 2026-12-01 |

## Tracking and reporting

| Item | Starts in | Needed by | Lead time | Status |
|---|---|---|---|---|
| Not a lead time | x | y | z | Not started |
"""

TODAY = dt.date(2026, 12, 8)


def day(n):
    return TODAY + dt.timedelta(days=n)


class OpenLeadTimes(unittest.TestCase):
    def test_lists_rows_not_done_from_the_lead_times_section_only(self):
        self.assertEqual(pr.open_lead_times(ROADMAP), [
            ('A quota', 'Step 0.1, once it exists', 'Step 2.0, the accounts', '7 days (assumed)', 'Requested 2026-12-07'),
            ('A review', 'Step 2.3', 'Step 5.2', '96 hours', 'Not started'),
        ])

    def test_a_roadmap_without_the_section_has_none(self):
        self.assertEqual(pr.open_lead_times('# Roadmap\n\n## Milestones\n'), [])

    def test_every_row_of_the_real_roadmap_can_be_checked(self):
        roadmap = (Path(__file__).resolve().parents[2] / 'docs/phase-1-russetleaf-dev/roadmap.md').read_text()
        rows = pr.open_lead_times(roadmap)
        self.assertTrue(rows)
        for row in rows:
            self.assertIsNotNone(pr.step_of(row[1]), row[0])
            self.assertIsNotNone(pr.lead_days(row[3]), row[0])


class Parsing(unittest.TestCase):
    def test_step_of(self):
        self.assertEqual(pr.step_of('Step 2.1b, its first session'), '2.1b')
        self.assertIsNone(pr.step_of('A follow-up a week later'))

    def test_lead_days(self):
        self.assertEqual(pr.lead_days('96 hours (AWS)'), 4)
        self.assertEqual(pr.lead_days('30 days'), 30)
        self.assertEqual(pr.lead_days('2 weeks of reports'), 14)
        self.assertIsNone(pr.lead_days('Days'))


class CheckLeadTime(unittest.TestCase):
    ROW = ('30 days of events', 'Step 7.1, which sets the retention', "Step 7.15's test", '30 days', 'Not started')

    def test_enough_time_between_the_steps(self):
        dates = {'7.1': (day(10), day(14)), '7.15': (day(60), day(70))}
        text, late = pr.check_lead_time(self.ROW, dates, set(), TODAY)
        self.assertFalse(late)
        self.assertIn('16 days to spare', text)

    def test_a_faster_pace_that_brings_the_steps_closer_makes_it_late(self):
        # The same work at twice the pace: step 7.15 now starts 20 days after step 7.1 finishes
        dates = {'7.1': (day(5), day(7)), '7.15': (day(27), day(32))}
        text, late = pr.check_lead_time(self.ROW, dates, set(), TODAY)
        self.assertTrue(late)
        self.assertIn('late by 10 days', text)

    def test_a_request_counts_from_its_date(self):
        row = ('A quota', 'Step 0.1', 'Step 2.0', '7 days', 'Requested 2026-12-07')
        text, late = pr.check_lead_time(row, {'2.0': (TODAY, day(20))}, {'0.1'}, TODAY)
        self.assertTrue(late)
        self.assertIn('late by 6 days', text)

    def test_a_start_step_done_without_a_request(self):
        row = ('A review', 'Step 2.3', 'Step 5.2', '4 days', 'Not started')
        text, late = pr.check_lead_time(row, {'5.2': (day(30), day(40))}, {'2.3'}, TODAY)
        self.assertFalse(late)
        self.assertIn('start it now', text)

    def test_follow_ups_and_waits_inside_a_step(self):
        follow = ('Loki after a week', 'Step 4.6', 'A follow-up a week later', '7 days', 'Not started')
        self.assertEqual(pr.check_lead_time(follow, {'4.6': (day(1), day(5))}, set(), TODAY)[1], False)
        inside = ('Scores', 'Step 2.1b', "Step 2.1b's test", '1 day', 'Not started')
        self.assertIn('inside step 2.1b', pr.check_lead_time(inside, {'2.1b': (day(1), day(5))}, set(), TODAY)[0])

    def test_a_row_that_cannot_be_read_is_flagged(self):
        row = ('Vague', 'When ready', 'Step 5.2', 'Days', 'Not started')
        self.assertTrue(pr.check_lead_time(row, {}, set(), TODAY)[1])


def issue(number, title, state, label, closed='', body=''):
    return {'number': number, 'title': title, 'state': state, 'labels': [{'name': label}],
            'closedAt': closed, 'body': body}


class DeadlineSection(unittest.TestCase):
    """The code repo's security deadline issues and improvement I1-44's trigger (stubbed gh output)."""

    def test_open_issues_listed_with_due_and_past_due(self):
        issues = [issue(5, '[critical, due 2026-12-01] CVE-2026-1', 'OPEN', 'deadline:critical'),
                  issue(6, '[unrated, due 2026-12-20] WPVDB-2', 'OPEN', 'deadline:unrated'),
                  issue(7, 'Unrelated', 'OPEN', 'bug')]
        lines, met = pr.deadline_section(issues, TODAY)
        text = '\n'.join(lines)
        self.assertIn('| #5 | critical | 2026-12-01 | past due |', text)
        self.assertIn('| #6 | unrated | 2026-12-20 | open |', text)
        self.assertNotIn('#7', text)
        self.assertFalse(met)

    def test_trigger_met_at_two_overrated_in_90_days(self):
        body = lambda sev: f'- **Actual severity on review:** {sev} (filled in when the issue is closed)'
        issues = [issue(1, '[unrated, due 2026-11-02] A', 'CLOSED', 'deadline:unrated', '2026-11-03T10:00:00Z', body('medium')),
                  issue(2, '[unrated, due 2026-11-20] B', 'CLOSED', 'deadline:unrated', '2026-11-21T10:00:00Z', body('Low'))]
        lines, met = pr.deadline_section(issues, TODAY)
        self.assertTrue(met)
        self.assertIn('I1-44 trigger met: build the NVD severity lookup.', lines)

    def test_not_counted_when_old_critical_unfilled_or_rated(self):
        body = lambda sev: f'- **Actual severity on review:** {sev}'
        issues = [issue(1, 'A', 'CLOSED', 'deadline:unrated', '2026-08-01T00:00:00Z', body('low')),   # over 90 days
                  issue(2, 'B', 'CLOSED', 'deadline:unrated', '2026-12-01T00:00:00Z', body('critical')),
                  issue(3, 'C', 'CLOSED', 'deadline:unrated', '2026-12-01T00:00:00Z',
                        '- **Actual severity on review:** <critical|high|medium|low>'),               # not filled in
                  issue(4, 'D', 'CLOSED', 'deadline:high', '2026-12-01T00:00:00Z', body('low'))]       # not unrated
        lines, met = pr.deadline_section(issues, TODAY)
        self.assertFalse(met)
        self.assertIn('review: 0 (trigger at 2).', lines[-1])

    def test_no_issues(self):
        lines, met = pr.deadline_section([], TODAY)
        self.assertIn('| (none) | | | |', lines)
        self.assertFalse(met)


class AllInFactor(unittest.TestCase):
    def test_every_hour_since_the_baseline_over_the_hours_earned(self):
        self.assertAlmostEqual(pr.all_in_factor(146.4, 230.5, 12), 146.4 / 230.5)

    def test_one_until_three_steps_are_measured(self):
        self.assertEqual(pr.all_in_factor(40.0, 50.0, 2), 1.0)

    def test_one_with_nothing_earned_or_tracked(self):
        self.assertEqual(pr.all_in_factor(40.0, 0.0, 5), 1.0)
        self.assertEqual(pr.all_in_factor(0.0, 50.0, 5), 1.0)


if __name__ == '__main__':
    unittest.main()
