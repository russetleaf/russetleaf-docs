#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for progress_report.py's lead times: the roadmap table and the weekly date check.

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
        self.assertEqual(pr.step_of('Step 2.0b, its first session'), '2.0b')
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
        inside = ('Scores', 'Step 2.0b', "Step 2.0b's test", '1 day', 'Not started')
        self.assertIn('inside step 2.0b', pr.check_lead_time(inside, {'2.0b': (day(1), day(5))}, set(), TODAY)[0])

    def test_a_row_that_cannot_be_read_is_flagged(self):
        row = ('Vague', 'When ready', 'Step 5.2', 'Days', 'Not started')
        self.assertTrue(pr.check_lead_time(row, {}, set(), TODAY)[1])


if __name__ == '__main__':
    unittest.main()
